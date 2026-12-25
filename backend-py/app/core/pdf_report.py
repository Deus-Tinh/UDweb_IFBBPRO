"""Pure-stdlib multi-page A4 landscape PDF 1.4 tabular report generator for QT05."""
from __future__ import annotations

import unicodedata
from typing import Any

# A4 Landscape: 842 x 595 pt
_PAGE_W = 842
_PAGE_H = 595
_MARGIN_X = 36
_MARGIN_TOP = 42
_MARGIN_BOTTOM = 38


def _to_pdf_ascii(value: Any) -> str:
    """Normalize Vietnamese/Unicode text to clean printable ASCII for standard Type1 Helvetica/Courier."""
    if value is None:
        return ""
    text = str(value).replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    cleaned = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in stripped)
    return " ".join(cleaned.split())


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _truncate(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    if width <= 3:
        return text[:width]
    return text[: width - 2] + ".."


def build_tabular_pdf_bytes(
    *,
    title: str,
    subtitle: str,
    summary_lines: list[str],
    headers: list[str],
    rows: list[list[Any]],
) -> bytes:
    """Generate a valid multi-page PDF 1.4 binary with crisp monospace table layout."""
    safe_title = _to_pdf_ascii(title)
    safe_subtitle = _to_pdf_ascii(subtitle)
    safe_summary = [_to_pdf_ascii(line) for line in summary_lines if line]
    safe_headers = [_to_pdf_ascii(h) for h in headers]
    safe_rows = [[_to_pdf_ascii(cell) for cell in row] for row in rows]

    # Compute fixed character column widths to fit ~124 chars across 770pt in 8pt Courier
    num_cols = max(1, len(safe_headers))
    max_line_chars = 122
    raw_widths = [max(len(h), 6) for h in safe_headers]
    for r in safe_rows[:200]:
        for idx in range(min(num_cols, len(r))):
            raw_widths[idx] = max(raw_widths[idx], min(len(r[idx]), 26))

    sep_total = 3 * (num_cols - 1)
    avail = max(num_cols * 6, max_line_chars - sep_total)
    total_raw = sum(raw_widths) or 1
    col_widths = [max(6, int(w * avail / total_raw)) for w in raw_widths]
    while sum(col_widths) > avail:
        widest = max(range(num_cols), key=lambda i: col_widths[i])
        if col_widths[widest] <= 6:
            break
        col_widths[widest] -= 1

    def _fmt_row(cells: list[str]) -> str:
        padded = [
            _truncate(cells[i] if i < len(cells) else "", col_widths[i]).ljust(col_widths[i])
            for i in range(num_cols)
        ]
        return " | ".join(padded)

    header_line = _fmt_row(safe_headers)
    divider_line = "-" * min(len(header_line), max_line_chars)
    body_lines = [_fmt_row(r) for r in safe_rows] or ["(Khong co du lieu phu hop bo loc)"]

    # Paginate body lines cleanly
    pages_streams: list[bytes] = []
    first_page_capacity = max(12, 30 - len(safe_summary))
    other_page_capacity = 36

    chunks: list[list[str]] = []
    if len(body_lines) <= first_page_capacity:
        chunks.append(body_lines)
    else:
        chunks.append(body_lines[:first_page_capacity])
        pos = first_page_capacity
        while pos < len(body_lines):
            chunks.append(body_lines[pos : pos + other_page_capacity])
            pos += other_page_capacity

    total_pages = len(chunks)
    for page_idx, chunk in enumerate(chunks, start=1):
        ops: list[str] = []
        y = _PAGE_H - _MARGIN_TOP

        # Header banner
        ops.append("BT")
        ops.append(f"/F2 13 Tf {_MARGIN_X} {y} Td ({_pdf_escape(safe_title)}) Tj")
        ops.append("ET")
        y -= 18

        ops.append("BT")
        ops.append(f"/F1 9 Tf {_MARGIN_X} {y} Td ({_pdf_escape(safe_subtitle)}) Tj")
        ops.append("ET")
        y -= 16

        if page_idx == 1 and safe_summary:
            for s_line in safe_summary:
                ops.append("BT")
                ops.append(f"/F1 9 Tf {_MARGIN_X} {y} Td ({_pdf_escape(s_line)}) Tj")
                ops.append("ET")
                y -= 13
            y -= 6

        # Table header
        ops.append("BT")
        ops.append(f"/F3 8 Tf {_MARGIN_X} {y} Td ({_pdf_escape(header_line)}) Tj")
        ops.append("ET")
        y -= 11
        ops.append("BT")
        ops.append(f"/F3 8 Tf {_MARGIN_X} {y} Td ({_pdf_escape(divider_line)}) Tj")
        ops.append("ET")
        y -= 12

        # Rows
        for line in chunk:
            ops.append("BT")
            ops.append(f"/F3 8 Tf {_MARGIN_X} {y} Td ({_pdf_escape(line)}) Tj")
            ops.append("ET")
            y -= 12

        # Footer page number
        footer = f"IFBBPRO Language Center - Trang {page_idx}/{total_pages}"
        ops.append("BT")
        ops.append(f"/F1 8 Tf {_MARGIN_X} {_MARGIN_BOTTOM - 14} Td ({_pdf_escape(footer)}) Tj")
        ops.append("ET")

        pages_streams.append("\n".join(ops).encode("latin-1"))

    # Assemble valid PDF 1.4 objects with accurate xref byte offsets
    # Object IDs:
    # 1: Catalog, 2: Pages, 3: Helvetica (/F1), 4: Helvetica-Bold (/F2), 5: Courier (/F3)
    # Per page i (0-based): content_id = 6 + 2*i, page_id = 7 + 2*i
    objects: dict[int, bytes] = {}
    objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    objects[4] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"
    objects[5] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"

    page_ids: list[int] = []
    for idx, stream_bytes in enumerate(pages_streams):
        content_id = 6 + 2 * idx
        page_id = 7 + 2 * idx
        page_ids.append(page_id)
        objects[content_id] = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_W} {_PAGE_H}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[2] = f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>".encode("ascii")
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"

    max_id = max(objects.keys())
    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}
    for obj_id in range(1, max_id + 1):
        offsets[obj_id] = len(buf)
        buf.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.extend(objects[obj_id])
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {max_id + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for obj_id in range(1, max_id + 1):
        buf.extend(f"{offsets[obj_id]:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)
