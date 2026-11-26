import sys
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, send_file

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR / "scripts"))
import export_data  # noqa: E402

JSON_FILE = export_data.OUTPUT_FILE
HTML_FILE = PROJECT_DIR / "index.html"

app = Flask(__name__, static_folder=str(PROJECT_DIR / "static"), static_url_path="/static")

_lock = threading.Lock()
_status = {"last_sync": None, "source": None, "counts": {}, "warnings": [], "error": None}
_last_attempt = 0.0


def _source_files(config):
    """Local files that feed the JSON (empty for Google Sheets)."""
    if config["source"] == "csv":
        folder = PROJECT_DIR / config.get("csv_dir", "data/source")
        return [folder / f"{name}.csv" for name in export_data.SCHEMA]
    if config["source"] == "excel":
        return [PROJECT_DIR / config.get("excel_file", "data/source/portal_data.xlsx")]
    return []


def _is_stale(config):
    if not JSON_FILE.exists():
        return True
    built = JSON_FILE.stat().st_mtime
    files = _source_files(config)
    if files:  # csv / excel: rebuild as soon as you save a file
        return any(f.exists() and f.stat().st_mtime > built for f in files)
    return time.time() - built > config.get("refresh_seconds", 300)  # google_sheets


def sync(force=False):
    """Rebuild dashboard_data.json when the source changed. Never raises: on failure the
    last good JSON keeps being served and the error is reported by /api/status."""
    global _last_attempt
    with _lock:
        config = export_data.load_config()
        if not force and not _is_stale(config):
            return
        if not force and time.time() - _last_attempt < 15 and JSON_FILE.exists():
            return  # don't hammer a failing source
        _last_attempt = time.time()
        try:
            counts, warnings = export_data.build_dashboard_data()
            _status.update(last_sync=time.strftime("%Y-%m-%d %H:%M:%S"), source=config["source"],
                           counts=counts, warnings=warnings, error=None)
        except Exception as exc:  # noqa: BLE001
            _status["error"] = str(exc)
            print(f"[sync] FAILED: {exc}", file=sys.stderr)


@app.get("/")
def home():
    return send_file(HTML_FILE)


@app.get("/dashboard_data.json")
@app.get("/data/processed/dashboard_data.json")
@app.get("/api/data")
def dashboard_data():
    sync()
    if not JSON_FILE.exists():
        return jsonify(error=_status["error"] or "No data available yet"), 503
    response = send_file(JSON_FILE, mimetype="application/json")
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/refresh")
@app.get("/api/refresh")
def refresh():
    """Force a re-sync now, e.g. open http://127.0.0.1:5000/api/refresh after editing a sheet."""
    sync(force=True)
    return jsonify(_status), (500 if _status["error"] else 200)


@app.get("/api/status")
def status():
    return jsonify(_status)


if __name__ == "__main__":
    sync(force=True)
    app.run(debug=True)
