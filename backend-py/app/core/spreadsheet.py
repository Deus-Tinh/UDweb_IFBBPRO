"""Pure-stdlib CSV & XLSX (OOXML) utilities for HS06 student import/export."""
from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from datetime import date, timedelta
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

MAX_XLSX_ZIP_BYTES = 5 * 1024 * 1024  # 5 MB compressed
MAX_XLSX_UNCOMPRESSED_BYTES = 15 * 1024 * 1024  # 15 MB uncompressed (zip-bomb guard)
MAX_XLSX_ENTRIES = 100

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_COL_REF_RE = re.compile(r"^([A-Za-z]+)")

_XLSX_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_XLSX_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_XLSX_NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def sanitize_spreadsheet_cell(value: Any) -> str:
    """Neutralize CSV/Excel formula injection (OWASP) for string output."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def normalize_header_key(raw: str) -> str:
    """Normalize header names (strip accents, punctuation, whitespace) for matching."""
    cleaned = raw.lstrip("\ufeff").strip().lower()
    cleaned = cleaned.replace("*", "").replace("(", " ").replace(")", " ")
    decomposed = unicodedata.normalize("NFD", cleaned)
    ascii_only = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    ascii_only = ascii_only.replace("đ", "d")
    return re.sub(r"[^a-z0-9]+", "", ascii_only)


def _col_letters_to_index(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _col_index_to_letters(index: int) -> str:
    letters: list[str] = []
    n = index + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(ord("A") + rem))
    return "".join(reversed(letters))


def excel_serial_to_ymd(raw_number: str) -> str | None:
    """Convert an Excel 1900-system serial date (e.g., 37015) to YYYY-MM-DD."""
    try:
        serial = float(raw_number)
    except ValueError:
        return None
    days = int(serial)
    # Valid realistic birth/event date range: 1920-01-01 (~7306) to 2100-01-01 (~73051)
    if days < 7300 or days > 73100:
        return None
    # Excel 1900 epoch with Lotus 1-2-3 leap year bug offset -> 1899-12-30
    target = date(1899, 12, 30) + timedelta(days=days)
    return target.strftime("%Y-%m-%d")


def normalize_spreadsheet_date(raw: Any) -> str:
    """Normalize YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, or Excel serial date to YYYY-MM-DD."""
    if raw is None:
        return ""
    text = str(raw).strip()
    if text == "":
        return ""
    if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return text
    # Support DD/MM/YYYY or D/M/YYYY or DD-MM-YYYY
    m = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", text)
    if m:
        day_num, month_num, year_num = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"{year_num:04d}-{month_num:02d}-{day_num:02d}"
    # Support YYYY/MM/DD
    m2 = re.match(r"^(\d{4})/(\d{1,2})/(\d{1,2})$", text)
    if m2:
        year_num, month_num, day_num = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        return f"{year_num:04d}-{month_num:02d}-{day_num:02d}"
    # Support pure numeric Excel serial date
    if re.match(r"^\d+(\.\d+)?$", text):
        converted = excel_serial_to_ymd(text)
        if converted is not None:
            return converted
    return text


def build_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    """Generate UTF-8 with BOM CSV bytes with formula-injection neutralization."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow([sanitize_spreadsheet_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_spreadsheet_cell(cell) for cell in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def parse_csv_rows(csv_text: str) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Parse CSV text into (headers, [(excel_row_number, cell_values), ...])."""
    cleaned = csv_text.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(cleaned))
    all_rows = list(reader)
    if not all_rows:
        return [], []
    headers = [cell.strip() for cell in all_rows[0]]
    data_rows: list[tuple[int, list[str]]] = []
    for idx, row in enumerate(all_rows[1:], start=2):
        if all(cell.strip() == "" for cell in row):
            continue
        data_rows.append((idx, [cell.strip() for cell in row]))
    return headers, data_rows


def build_xlsx_bytes(
    sheet_name: str, headers: list[str], rows: list[list[Any]]
) -> bytes:
    """Generate a valid Office Open XML (.xlsx) workbook using pure Python stdlib."""
    safe_sheet = re.sub(r"[\[\]:*?/\\]", "", sheet_name).strip()[:31] or "Sheet1"

    def _cell_xml(row_num: int, col_idx: int, value: Any, style_id: int = 0) -> str:
        ref = f"{_col_index_to_letters(col_idx)}{row_num}"
        text = sanitize_spreadsheet_cell(value)
        escaped = xml_escape(text)
        style_attr = f' s="{style_id}"' if style_id else ""
        preserve = ' xml:space="preserve"' if (text.startswith(" ") or text.endswith(" ")) else ""
        return f'<c r="{ref}" t="inlineStr"{style_attr}><is><t{preserve}>{escaped}</t></is></c>'

    row_xml_parts: list[str] = []
    header_cells = "".join(_cell_xml(1, i, h, style_id=1) for i, h in enumerate(headers))
    row_xml_parts.append(f'<row r="1">{header_cells}</row>')

    for r_idx, row in enumerate(rows, start=2):
        cells = "".join(_cell_xml(r_idx, c_idx, val, style_id=0) for c_idx, val in enumerate(row))
        row_xml_parts.append(f'<row r="{r_idx}">{cells}</row>')

    # Compute reasonable column widths
    col_widths = [max(len(str(h)) + 4, 14) for h in headers]
    for row in rows[:200]:
        for idx, val in enumerate(row):
            if idx < len(col_widths):
                col_widths[idx] = min(max(col_widths[idx], len(str(val or "")) + 3), 42)
    cols_xml = "".join(
        f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths)
    )

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{_XLSX_NS_MAIN}">'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        "</worksheet>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{_XLSX_NS_MAIN}">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF0B1933"/><bgColor indexed="64"/></patternFill></fill>'
        "</fills>"
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{_XLSX_NS_MAIN}" xmlns:r="{_XLSX_NS_REL}">'
        f'<sheets><sheet name="{xml_escape(safe_sheet)}" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_XLSX_NS_PKG_REL}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_XLSX_NS_PKG_REL}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )

    out = io.BytesIO()
    with zipfile.ZipFile(out, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml.encode("utf-8"))
    return out.getvalue()


def _read_xlsx_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    ns = {"m": _XLSX_NS_MAIN}
    strings: list[str] = []
    for si in root.findall("m:si", ns):
        parts = [t.text or "" for t in si.findall(".//m:t", ns)]
        strings.append("".join(parts))
    return strings


def _resolve_first_sheet_path(zf: zipfile.ZipFile) -> str:
    names = set(zf.namelist())
    if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rel_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map: dict[str, str] = {}
        for rel in rel_root:
            rid = rel.attrib.get("Id")
            target = rel.attrib.get("Target")
            if rid and target:
                rel_map[rid] = target.lstrip("/")
        ns = {"m": _XLSX_NS_MAIN}
        first_sheet = wb_root.find(".//m:sheets/m:sheet", ns)
        if first_sheet is not None:
            rid = first_sheet.attrib.get(f"{{{_XLSX_NS_REL}}}id")
            if rid and rid in rel_map:
                target = rel_map[rid]
                candidate = target if target.startswith("xl/") else f"xl/{target}"
                if candidate in names:
                    return candidate
    if "xl/worksheets/sheet1.xml" in names:
        return "xl/worksheets/sheet1.xml"
    for name in sorted(names):
        if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
            return name
    raise ValueError("File Excel không chứa trang tính hợp lệ.")


def parse_xlsx_bytes(raw_bytes: bytes) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Parse first worksheet of an .xlsx file into (headers, [(excel_row_num, cells)])."""
    if len(raw_bytes) > MAX_XLSX_ZIP_BYTES:
        raise ValueError("Dung lượng file Excel vượt quá giới hạn 5MB.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes), mode="r")
    except zipfile.BadZipFile as exc:
        raise ValueError("File .xlsx không đúng định dạng Excel hợp lệ.") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_XLSX_ENTRIES:
            raise ValueError("Cấu trúc file Excel không hợp lệ (quá nhiều thành phần).")
        total_uncompressed = 0
        for info in infos:
            if ".." in info.filename or info.filename.startswith("/"):
                raise ValueError("Đường dẫn nội bộ trong file Excel không an toàn.")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise ValueError("Nội dung giải nén của file Excel vượt quá giới hạn an toàn.")

        shared_strings = _read_xlsx_shared_strings(zf)
        sheet_path = _resolve_first_sheet_path(zf)
        try:
            sheet_root = ET.fromstring(zf.read(sheet_path))
        except ET.ParseError as exc:
            raise ValueError("Nội dung XML của trang tính Excel bị lỗi.") from exc

    ns = {"m": _XLSX_NS_MAIN}
    parsed_rows: list[tuple[int, list[str]]] = []

    for row_el in sheet_root.findall(".//m:sheetData/m:row", ns):
        row_num_attr = row_el.attrib.get("r")
        row_num = int(row_num_attr) if row_num_attr and row_num_attr.isdigit() else len(parsed_rows) + 1
        row_map: dict[int, str] = {}
        next_col = 0
        for c_el in row_el.findall("m:c", ns):
            ref = c_el.attrib.get("r", "")
            m = _COL_REF_RE.match(ref)
            col_idx = _col_letters_to_index(m.group(1)) if m else next_col
            next_col = col_idx + 1

            cell_type = c_el.attrib.get("t", "")
            val = ""
            if cell_type == "inlineStr":
                parts = [t.text or "" for t in c_el.findall(".//m:t", ns)]
                val = "".join(parts)
            elif cell_type == "s":
                v_el = c_el.find("m:v", ns)
                if v_el is not None and v_el.text is not None and v_el.text.isdigit():
                    idx = int(v_el.text)
                    if 0 <= idx < len(shared_strings):
                        val = shared_strings[idx]
            elif cell_type == "b":
                v_el = c_el.find("m:v", ns)
                val = "true" if (v_el is not None and v_el.text == "1") else "false"
            else:
                v_el = c_el.find("m:v", ns)
                if v_el is not None and v_el.text is not None:
                    raw_num = v_el.text.strip()
                    # Avoid trailing ".0" when Excel encodes integer-like numbers as float
                    if cell_type in ("", "n") and re.match(r"^\d+\.0+$", raw_num):
                        raw_num = raw_num.split(".", 1)[0]
                    val = raw_num
            row_map[col_idx] = val.strip()

        if not row_map:
            continue
        max_col = max(row_map.keys())
        row_values = [row_map.get(i, "") for i in range(max_col + 1)]
        if all(cell == "" for cell in row_values):
            continue
        parsed_rows.append((row_num, row_values))

    if not parsed_rows:
        return [], []

    _, headers = parsed_rows[0]
    data_rows = parsed_rows[1:]
    return headers, data_rows
