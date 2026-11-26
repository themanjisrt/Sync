# History-GIS_2026

An interactive **Historical Geographic Information System (HGIS)** web portal and relational spatial database built to map, analyze, and visualize administrative decrees from the **Ottoman Complaints Register (*1 Numaralı Şikâyet Defteri*)** issued during 1059 Hijri (1649–1650 CE).

This digital humanities project connects central imperial directives issued by the **Divan-ı Hümayun** (Imperial Council) to their specific regional, provincial, and judicial destinations across Rumeli, Western Anatolia, the Levant, and East/South-East Anatolia.

## 🏛️ Ottoman HGIS: Imperial Decrees Spatial Explorer

### Key Features

- **Interactive spatial visualization** built with Leaflet.js and CartoDB basemaps.
- **Density heatmaps** highlighting petitioning clusters across Edirne, Bursa, Western Anatolia, and Syria/Aleppo.
- **Dynamic filtering and search** by complaint category, eyalet/province, or petitioner status.
- **Analytical dashboard** for decree distributions, recipient titles, and petitioner demographics.
- **Relational HGIS architecture** linking petitioners, administrative receivers, geographic locations, financial claims, and defendant groups.

### Relational Database Schema

The project structure links five primary relational entities:

1. `petitoners_table`: Legal status, gender (`male`, `female`, `group`), complaint type, and Hijri date.
2. `locations_table`: Ottoman settlement names (`receiver_location`), modern geographic names (`location_name`), and decimal coordinates (`lat`, `long`).
3. `receiver_table`: Bureaucratic recipient titles (*Kadi*, *Pasha*, *Vizier*, *Bostancıbaşı*).
4. `defendants_table`: Alleged perpetrators or accused parties.
5. `financials_table`: Extortion, loan, and debt figures in historical currencies (*Guruş*, *Akçe*).

### Tech Stack

- **Frontend:** HTML5, CSS3, JavaScript, Leaflet.js
- **Backend:** Python, Flask, Pandas, SQLite
- **Spatial analytics:** Matplotlib, Seaborn
- **Deployment:** Static hosting via GitHub Pages or the Flask development server

## Adding and updating data (no code editing)

The portal is **data-driven**. You never paste rows into HTML or JavaScript. Edit a table, and the portal updates.

```
CSV files  /  Excel workbook  /  Google Sheet   →   scripts/export_data.py   →   dashboard_data.json   →   portal
```

There are seven tables, all linked by `decree_id`: `petitioners`, `locations`, `receivers`, `defendants`,
`financial_claims`, `admin_hierarchy`, `resolutions`. To add a decree, add **one row per table** using the same
`decree_id` (a decree can have several rows in `locations` and `receivers`). Leave the other ID columns
(`location_id`, `claim_id` ...) blank, since they are numbered automatically.
See [DATA_ENTRY_GUIDE.md](DATA_ENTRY_GUIDE.md) for column-by-column rules.

### Choose where you enter data (`config.json` → `"source"`)

| Source | Set `"source"` to | You edit | When the portal updates |
|---|---|---|---|
| CSV files | `"csv"` | `data/source/*.csv` | on the next page load after you save (Flask) |
| Excel | `"excel"` | `data/source/portal_data.xlsx` (7 sheets) | on the next page load after you save (Flask) |
| Google Sheets | `"google_sheets"` | a Google Sheet (7 tabs) | within `refresh_seconds` (default 5 min), or instantly via `/api/refresh` |

**Google Sheets setup (once):**
1. Run `python scripts/make_excel_template.py`, upload `data/source/portal_data.xlsx` to Google Drive, and open it with *Save as Google Sheets*. Tab names must stay exactly as they are.
2. Share → General access → **Anyone with the link: Viewer**.
3. Copy the ID from the URL (`docs.google.com/spreadsheets/d/<THIS PART>/edit`) into `config.json` → `google_sheets.spreadsheet_id`, and set `"source": "google_sheets"`.

### Keeping the portal in sync

- **Flask (`python app.py`)**: automatic, as in the table above. Open `/api/refresh` to force a sync and `/api/status` to see row counts, validation warnings and the last error. If the sheet is unreachable, the portal keeps showing the last good data.
- **GitHub Pages (static)**: `.github/workflows/sync-data.yml` rebuilds and commits `dashboard_data.json` every hour, on every push that touches `data/source/`, and on demand from the *Actions* tab.
- **Manual**: `python scripts/export_data.py` (add `--source excel` to override, or `--strict` to fail on validation warnings).

The sync cleans the data for you: it removes blank rows, converts `1.0` to `1`, treats `null` as empty, fixes `woman` → `female`, calculates `normalized_gurus` (guruş + akçe ÷ 80) when blank, drops map points with invalid coordinates, and warns about unknown `decree_id`s or decrees missing rows in a table.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000> in a browser. The root-level `index.html` is retained for static hosting.

## Project Layout

- `config.json`: where the data comes from (csv / excel / google_sheets).
- `data/source/`: Source tables (7 CSVs and `portal_data.xlsx`).
- `scripts/export_data.py`: the sync engine (source → JSON, with validation).
- `data/processed/`: Dashboard JSON, GIS CSV, and SQLite database.
- `data/exports/excel/`: Excel workbooks exported from the CSV files.
- `assets/`: Generated charts.
- `static/`: Dashboard stylesheet and JavaScript.
- `scripts/`: Data export and analysis scripts.
- `archive/`: Preserved older dashboard HTML versions.

## Data Workflow

- Run `python scripts/export_data.py` to rebuild `data/processed/dashboard_data.json`.
- Run `python scripts/export_excel.py` to create a separate `.xlsx` workbook for each CSV in `data/exports/excel/`.
- Run `python scripts/analyze.py` to rebuild the GIS CSV and SQLite database in `data/processed/`, and charts in `assets/`.

## Accessibility

- Use the decree list and expandable map table as text alternatives to the map.
- Open each chart's table to read its data without relying on color or graphics.
- The interface supports keyboard focus, announces filter and selection updates, and respects reduced-motion preferences.
- These improvements are not a legal compliance certification. Test with keyboard and screen-reader users and verify color contrast before public release.

## Citation & Archival Source

Data transcribed and standardized from the **Presidency of State Archives (Devlet Arşivleri Başkanlığı)**: *1 Numaralı Şikâyet Defteri (1059 / 1649–1650)*.
