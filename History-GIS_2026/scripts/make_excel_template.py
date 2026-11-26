"""Create data/source/portal_data.xlsx (one sheet per table) from the CSVs in data/source/.

Run this once to get a ready-to-edit workbook. You can also upload the file to Google
Drive and open it as a Google Sheet to use the Google Sheets source.
"""
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_data import PROJECT_DIR, SCHEMA  # noqa: E402

OUT = PROJECT_DIR / "data" / "source" / "portal_data.xlsx"
DROPDOWNS = {("petitioners", "petitioner_gender"): '"male,female,group"'}
ID_COLUMNS = {"decree_id", "location_id", "receiver_id", "defendant_id", "claim_id", "hier_id", "resolution_id"}
HEADER_FILL = PatternFill("solid", fgColor="14213D")


def main():
    wb = Workbook()
    wb.remove(wb.active)
    for name, spec in SCHEMA.items():
        df = pd.read_csv(PROJECT_DIR / "data" / "source" / f"{name}.csv", dtype=str, keep_default_na=False)
        df = df.replace({"null": ""})
        ws = wb.create_sheet(name)
        ws.append(spec["columns"])
        for row in df[spec["columns"]].itertuples(index=False):
            cells = []
            for col, val in zip(spec["columns"], row):
                if val == "":
                    cells.append(None)
                elif col in spec["ints"]:
                    cells.append(int(float(val)))
                elif col in spec["floats"]:
                    cells.append(float(val))
                elif col == "year" and val.isdecimal():
                    cells.append(int(val))
                else:
                    cells.append(val)
            ws.append(cells)
        for c in ws[1]:
            c.font = Font(bold=True, color="F7F4EC")
            c.fill = HEADER_FILL
            c.alignment = Alignment(vertical="center")
        ws.freeze_panes = "A2"
        for i, col in enumerate(spec["columns"], 1):
            longest = max([len(str(col))] + [len(str(c.value or "")) for c in ws[get_column_letter(i)][1:60]])
            ws.column_dimensions[get_column_letter(i)].width = min(max(longest + 2, 10), 60 if col not in ID_COLUMNS else 12)
        for (sheet, col), formula in DROPDOWNS.items():
            if sheet == name:
                letter = get_column_letter(spec["columns"].index(col) + 1)
                dv = DataValidation(type="list", formula1=formula, allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(f"{letter}2:{letter}2000")
    wb.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
