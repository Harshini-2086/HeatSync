"""Regenerate the committed valid and deliberately-invalid Excel samples.

The runtime reads workbooks with pandas/openpyxl. This small generator uses only the
standard library so contributors can recreate the sample before installing Python deps.
"""
from datetime import date
from pathlib import Path
import sys
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.constants import REQUIRED_EXCEL_COLUMNS
from app.services.seed_service import sample_task_rows


OUTPUT_DIR = Path(__file__).resolve().parents[1] / "sample_data"


def display_row(row: dict) -> list:
    return [
        row["external_id"], row["name"], row["task_date"], row["start_time"], row["duration_minutes"],
        row["work_zone_name"], row["task_intensity"], row["number_of_workers"], row["worker_team"],
        row["equipment_required"], row["vehicle_required"], row["deadline"],
        "Yes" if row["can_be_moved"] else "No", "Yes" if row["outdoor_task"] else "No",
    ]


def column_name(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def cell_xml(value, row_number: int, column_number: int, header: bool = False) -> str:
    reference = f"{column_name(column_number)}{row_number}"
    style = ' s="1"' if header else ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{reference}"{style}><v>{value}</v></c>'
    text = "" if value is None else str(value)
    return f'<c r="{reference}" t="inlineStr"{style}><is><t>{escape(text)}</t></is></c>'


def write_workbook(path: Path, rows: list[list]) -> None:
    all_rows = [list(REQUIRED_EXCEL_COLUMNS), *rows]
    sheet_rows = []
    for row_number, row in enumerate(all_rows, start=1):
        cells = "".join(cell_xml(value, row_number, column_number, row_number == 1) for column_number, value in enumerate(row, start=1))
        sheet_rows.append(f'<row r="{row_number}">{cells}</row>')
    last_cell = f"{column_name(len(REQUIRED_EXCEL_COLUMNS))}{len(all_rows)}"
    sheet_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <dimension ref="A1:{last_cell}"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>
  <sheetFormatPr defaultRowHeight="15"/><sheetData>{''.join(sheet_rows)}</sheetData><autoFilter ref="A1:{last_cell}"/>
</worksheet>'''
    content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'''
    package_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'''
    workbook = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Daily Schedule" sheetId="1" r:id="rId1"/></sheets></workbook>'''
    workbook_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'''
    styles = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF174C3C"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'''
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", package_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", styles)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    task_rows = sample_task_rows(date(2026, 8, 8))
    valid = [display_row(row) for row in task_rows]
    write_workbook(OUTPUT_DIR / "sample_schedule.xlsx", valid)

    invalid = [row.copy() for row in valid[:6]]
    invalid[2][1] = None  # Excel row 4: missing Task_Name
    invalid[3][5] = "Zone X"
    invalid[4][0] = invalid[3][0]  # repeated T004
    invalid[5][4] = 0
    write_workbook(OUTPUT_DIR / "invalid_schedule.xlsx", invalid)
    print(f"Wrote {OUTPUT_DIR / 'sample_schedule.xlsx'}")
    print(f"Wrote {OUTPUT_DIR / 'invalid_schedule.xlsx'}")


if __name__ == "__main__":
    main()
