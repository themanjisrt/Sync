"""Build data/processed/dashboard_data.json from your data tables.

Data can come from three places (set "source" in config.json, or override with
--source / the PORTAL_DATA_SOURCE environment variable):

    csv           one CSV per table in data/source/            (default)
    excel         one workbook, one sheet per table            (data/source/portal_data.xlsx)
    google_sheets one Google Sheet, one tab per table          (sheet shared "anyone with the link: Viewer")

Usage:
    python scripts/export_data.py                    # use config.json
    python scripts/export_data.py --source excel
    python scripts/export_data.py --strict           # exit with error if validation finds problems
"""
import argparse
import io
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
CONFIG_FILE = PROJECT_DIR / "config.json"
OUTPUT_FILE = PROJECT_DIR / "data" / "processed" / "dashboard_data.json"

# Google "gviz" CSV endpoint: works for any sheet shared as "Anyone with the link can view".
GSHEETS_URL = (
    "https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={tab}"
)

# table name -> (primary-key column, [all columns in order], int columns, float columns)
SCHEMA = {
    "petitioners": {
        "pk": None,
        "columns": ["decree_id", "petitioner_name", "petitioner_title",
                    "petitioner_gender", "complaint_subject", "month", "year"],
        "ints": ["decree_id"],
        "floats": [],
    },
    "locations": {
        "pk": "location_id",
        "columns": ["location_id", "decree_id", "location_name", "receiver_location", "lat", "long"],
        "ints": ["location_id", "decree_id"],
        "floats": ["lat", "long"],
    },
    "receivers": {
        "pk": "receiver_id",
        "columns": ["receiver_id", "decree_id", "receiver_title"],
        "ints": ["receiver_id", "decree_id"],
        "floats": [],
    },
    "defendants": {
        "pk": "defendant_id",
        "columns": ["defendant_id", "decree_id", "defendant_name", "defendant_category", "defendant_status"],
        "ints": ["defendant_id", "decree_id"],
        "floats": [],
    },
    "financial_claims": {
        "pk": "claim_id",
        "columns": ["claim_id", "decree_id", "amount_gurus", "amount_akce",
                    "normalized_gurus", "claim_type", "quantification"],
        "ints": ["claim_id", "decree_id"],
        "floats": ["amount_gurus", "amount_akce", "normalized_gurus"],
    },
    "admin_hierarchy": {
        "pk": "hier_id",
        "columns": ["hier_id", "decree_id", "eyalet", "sancak", "kaza", "karye_or_nefs"],
        "ints": ["hier_id", "decree_id"],
        "floats": [],
    },
    "resolutions": {
        "pk": "resolution_id",
        "columns": ["resolution_id", "decree_id", "directive_type", "directive_summary", "target_authority"],
        "ints": ["resolution_id", "decree_id"],
        "floats": [],
    },
}
AKCE_PER_GURUS = 80
GENDER_FIX = {"woman": "female", "women": "female", "man": "male", "men": "male"}


class DataError(Exception):
    """Raised when the source data cannot be read at all."""


def load_config():
    config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    env_source = os.environ.get("PORTAL_DATA_SOURCE")
    if env_source:
        config["source"] = env_source
    env_sheet = os.environ.get("PORTAL_SHEET_ID")
    if env_sheet:
        config["google_sheets"]["spreadsheet_id"] = env_sheet
    return config


# --------------------------------------------------------------------------- readers
def read_csv_tables(config):
    folder = PROJECT_DIR / config.get("csv_dir", "data/source")
    tables = {}
    for name in SCHEMA:
        path = folder / f"{name}.csv"
        if not path.exists():
            raise DataError(f"Missing file: {path}")
        try:
            tables[name] = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        except pd.errors.ParserError as exc:
            raise DataError(
                f"{path.name} could not be read: {exc} "
                "(a row has the wrong number of columns, or two rows are joined on one line)"
            ) from exc
    return tables


def read_excel_tables(config):
    path = PROJECT_DIR / config.get("excel_file", "data/source/portal_data.xlsx")
    if not path.exists():
        raise DataError(f"Missing workbook: {path}")
    sheets = pd.read_excel(path, sheet_name=None, dtype=str, keep_default_na=False, engine="openpyxl")
    tables = {}
    for name in SCHEMA:
        if name not in sheets:
            raise DataError(f'Workbook has no sheet named "{name}". Found: {", ".join(sheets)}')
        tables[name] = sheets[name]
    return tables


def read_google_tables(config):
    gs = config["google_sheets"]
    sheet_id = gs.get("spreadsheet_id", "")
    template = os.environ.get("PORTAL_GSHEETS_URL_TEMPLATE", GSHEETS_URL)  # override is used by tests
    if not sheet_id or sheet_id.startswith("PASTE_"):
        raise DataError('Set google_sheets.spreadsheet_id in config.json (or the PORTAL_SHEET_ID variable).')
    tables = {}
    for name in SCHEMA:
        tab = gs["tabs"].get(name, name)
        url = template.format(sheet_id=sheet_id, tab=urllib.parse.quote(tab))
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                text = response.read().decode("utf-8-sig")
        except Exception as exc:  # network error, 404, sheet not shared...
            raise DataError(
                f'Could not download tab "{tab}" from Google Sheets ({exc}). '
                'Check the sheet ID, the tab name, and that sharing is "Anyone with the link: Viewer".'
            ) from exc
        if text.lstrip().lower().startswith("<!doctype html") or "<html" in text[:200].lower():
            raise DataError(
                f'Google returned a web page instead of data for tab "{tab}". '
                'The sheet is probably not shared as "Anyone with the link: Viewer".'
            )
        tables[name] = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    return tables


READERS = {"csv": read_csv_tables, "excel": read_excel_tables, "google_sheets": read_google_tables}


# --------------------------------------------------------------------------- cleaning
def clean_table(name, df, warnings):
    spec = SCHEMA[name]
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    missing = [c for c in spec["columns"] if c not in df.columns]
    if missing:
        raise DataError(f'Table "{name}" is missing column(s): {", ".join(missing)}')
    df = df[spec["columns"]]

    # trim whitespace; treat "null"/"nan"/"n/a"-style text as empty
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()
        df.loc[df[col].str.lower().isin(["null", "nan", "none"]), col] = ""

    # drop rows that have no decree_id (blank spreadsheet rows)
    blank_rows = (df["decree_id"] == "").sum()
    df = df[df["decree_id"] != ""].copy()
    if blank_rows:
        warnings.append(f"{name}: ignored {blank_rows} row(s) with no decree_id")

    for col in spec["ints"] + spec["floats"]:
        df[col] = pd.to_numeric(df[col].str.replace(",", "", regex=False), errors="coerce")
    bad_id = df["decree_id"].isna()
    if bad_id.any():
        warnings.append(f"{name}: ignored {bad_id.sum()} row(s) whose decree_id is not a number")
        df = df[~bad_id].copy()

    # auto-number the primary key when you leave it blank for new rows
    pk = spec["pk"]
    if pk:
        next_id = int(df[pk].max()) + 1 if df[pk].notna().any() else 1
        for idx in df.index[df[pk].isna()]:
            df.at[idx, pk] = next_id
            next_id += 1
        dup = df[pk].duplicated(keep=False)
        if dup.any():
            warnings.append(f"{name}: duplicate {pk} values: {sorted(df.loc[dup, pk].astype(int).unique())[:10]}")

    for col in spec["ints"]:
        df[col] = df[col].astype("Int64")
    return df


def apply_rules(tables, warnings):
    """Domain rules that go beyond cell cleaning."""
    pet = tables["petitioners"]
    pet["petitioner_gender"] = pet["petitioner_gender"].str.lower().replace(GENDER_FIX)
    odd = set(pet["petitioner_gender"]) - {"male", "female", "group", ""}
    if odd:
        warnings.append(f"petitioners: unusual petitioner_gender value(s) {sorted(odd)} (expected male / female / group)")
    # "1059" -> 1059 (number); "1058 / 1059" stays text
    pet["year"] = pet["year"].apply(lambda y: int(y) if str(y).isdecimal() else (y or None))
    if pet["decree_id"].duplicated().any():
        dups = sorted(pet.loc[pet["decree_id"].duplicated(), "decree_id"].astype(int))
        warnings.append(f"petitioners: decree_id must be unique, repeated: {dups}")

    fin = tables["financial_claims"]
    for col in ("amount_gurus", "amount_akce"):
        fin[col] = fin[col].fillna(0)
    computed = fin["amount_gurus"] + fin["amount_akce"] / AKCE_PER_GURUS
    fin["normalized_gurus"] = fin["normalized_gurus"].fillna(computed).round(4)

    loc = tables["locations"]
    bad = loc[loc["lat"].isna() | loc["long"].isna() | ~loc["lat"].between(-90, 90) | ~loc["long"].between(-180, 180)]
    if len(bad):
        warnings.append(
            f"locations: {len(bad)} row(s) with missing/invalid lat/long will not appear on the map "
            f"(location_id {sorted(bad['location_id'].astype(int))[:10]})"
        )
        tables["locations"] = loc.drop(bad.index)

    known = set(pet["decree_id"].astype(int))
    for name, df in tables.items():
        if name == "petitioners":
            continue
        orphans = sorted(set(df["decree_id"].astype(int)) - known)
        if orphans:
            warnings.append(f"{name}: decree_id {orphans[:10]} has no matching row in petitioners")
    for name in ("defendants", "financial_claims", "admin_hierarchy", "resolutions"):
        missing = sorted(known - set(tables[name]["decree_id"].astype(int)))
        if missing:
            warnings.append(f"{name}: no row for decree_id {missing[:10]} (portal shows placeholders)")


def to_records(df):
    return json.loads(df.astype(object).where(df.notna(), None).to_json(orient="records", force_ascii=False))


# --------------------------------------------------------------------------- main API
def build_dashboard_data(source=None, output=OUTPUT_FILE):
    """Read the chosen source, clean it, write the JSON. Returns (counts, warnings)."""
    config = load_config()
    source = source or config["source"]
    if source not in READERS:
        raise DataError(f'Unknown source "{source}". Use one of: {", ".join(READERS)}')

    raw = READERS[source](config)
    warnings = []
    tables = {name: clean_table(name, df, warnings) for name, df in raw.items()}
    apply_rules(tables, warnings)

    data = {name: to_records(df) for name, df in tables.items()}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(output)  # atomic: the portal never sees a half-written file
    return {name: len(rows) for name, rows in data.items()}, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=list(READERS), help="override config.json")
    parser.add_argument("--strict", action="store_true", help="fail when validation finds problems")
    args = parser.parse_args()
    try:
        counts, warnings = build_dashboard_data(args.source)
    except DataError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Exported dashboard data to {OUTPUT_FILE}")
    for name, n in counts.items():
        print(f"  {name:<18}{n:>4} rows")
    if warnings:
        print("\nWarnings:")
        for w in warnings:
            print(f"  - {w}")
        if args.strict:
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
