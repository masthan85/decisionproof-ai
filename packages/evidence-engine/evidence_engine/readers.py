"""Read untrusted supplier documents into text spans with precise source locators.

Every span keeps where it came from (page and bounding box, sheet and cell, paragraph,
row and column, or line) so that any figure can be traced back and highlighted.
Documents are data only: nothing in them is ever executed or obeyed.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field

MAX_BYTES = 10 * 1024 * 1024
# A small file can expand into hours of work. These bounds are far above any real quotation.
MAX_UNPACKED_BYTES = 60 * 1024 * 1024
MAX_PAGES = 200
MAX_SPANS = 20_000
ALLOWED = {".pdf", ".xlsx", ".docx", ".csv", ".txt", ".eml", ".md", ".png", ".jpg", ".jpeg"}


class UnreadableDocument(Exception):
    """Raised when a document cannot be read. The pipeline records it, never guesses."""


@dataclass
class Span:
    text: str
    locator: dict
    method: str  # pdf-text | pdf-ocr | xlsx-cell | docx-paragraph | docx-table | csv-cell | text-line
    hidden: bool = False  # e.g. white or tiny text in a PDF


@dataclass
class ReadResult:
    spans: list[Span]
    pages: int = 0
    warnings: list[str] = field(default_factory=list)


def sniff_ok(name: str, data: bytes) -> str:
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    if ext not in ALLOWED:
        raise UnreadableDocument(f"File type {ext or 'unknown'} is not accepted")
    if len(data) == 0:
        raise UnreadableDocument("The file is empty")
    if len(data) > MAX_BYTES:
        raise UnreadableDocument("The file is larger than 10 MB")
    magic = {
        ".pdf": data[:5] == b"%PDF-",
        ".xlsx": data[:2] == b"PK",
        ".docx": data[:2] == b"PK",
        ".png": data[:8] == b"\x89PNG\r\n\x1a\n",
        ".jpg": data[:3] == b"\xff\xd8\xff",
        ".jpeg": data[:3] == b"\xff\xd8\xff",
    }
    if ext in magic and not magic[ext]:
        raise UnreadableDocument("The file contents do not match its extension")
    if ext in (".xlsx", ".docx"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                unpacked = sum(i.file_size for i in z.infolist())
        except zipfile.BadZipFile as exc:
            raise UnreadableDocument("The file is damaged") from exc
        if unpacked > MAX_UNPACKED_BYTES:
            raise UnreadableDocument("The file expands to more than can be read safely")
    return ext


def read_document(name: str, data: bytes) -> ReadResult:
    ext = sniff_ok(name, data)
    result = _read(ext, data)
    if len(result.spans) > MAX_SPANS:
        raise UnreadableDocument("The document is too long to read safely. Send the pricing pages on their own.")
    return result


def _read(ext: str, data: bytes) -> ReadResult:
    try:
        if ext == ".pdf":
            return _read_pdf(data)
        if ext == ".xlsx":
            return _read_xlsx(data)
        if ext == ".docx":
            return _read_docx(data)
        if ext == ".csv":
            return _read_csv(data)
        if ext in (".png", ".jpg", ".jpeg"):
            return _read_image(data)
        return _read_text(data)
    except UnreadableDocument:
        raise
    except Exception as exc:  # corrupted files must fail loudly but safely
        raise UnreadableDocument(f"The document could not be read ({type(exc).__name__})") from exc


def _read_pdf(data: bytes) -> ReadResult:
    import pymupdf as fitz

    doc = fitz.open(stream=data, filetype="pdf")
    spans: list[Span] = []
    warnings: list[str] = []
    if len(doc) > MAX_PAGES:
        raise UnreadableDocument(f"The document is too long to read safely (more than {MAX_PAGES} pages)")
    for pno, page in enumerate(doc, start=1):
        d = page.get_text("dict")
        page_spans = 0
        for block in d.get("blocks", []):
            for line in block.get("lines", []):
                parts = line.get("spans", [])
                text = "".join(s.get("text", "") for s in parts).strip()
                if not text:
                    continue
                hidden = any(_is_hidden(s) for s in parts)
                x0, y0, x1, y1 = line["bbox"]
                spans.append(
                    Span(
                        text=text,
                        locator={"page": pno, "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
                                 "page_size": [round(page.rect.width, 1), round(page.rect.height, 1)]},
                        method="pdf-text",
                        hidden=hidden,
                    )
                )
                page_spans += 1
        if page_spans == 0:
            ocr = _ocr_page(page, pno)
            if ocr:
                spans.extend(ocr)
                warnings.append(f"Page {pno} had no text layer; read with OCR")
            else:
                warnings.append(f"Page {pno} had no readable text")
    if not spans:
        raise UnreadableDocument("No readable text was found in the PDF")
    return ReadResult(spans=spans, pages=len(doc), warnings=warnings)


def _is_hidden(span: dict) -> bool:
    color = span.get("color", 0)
    size = span.get("size", 12)
    return color == 0xFFFFFF or size < 2


def _ocr_page(page, pno: int) -> list[Span]:
    try:
        import pytesseract
        from PIL import Image
    except Exception:
        return []
    pix = page.get_pixmap(dpi=200)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    scale = page.rect.width / pix.width
    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list[int]] = {}
    for i, word in enumerate(data["text"]):
        if word.strip():
            lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(i)
    out = []
    for idxs in lines.values():
        text = " ".join(data["text"][i] for i in idxs)
        x0 = min(data["left"][i] for i in idxs) * scale
        y0 = min(data["top"][i] for i in idxs) * scale
        x1 = max(data["left"][i] + data["width"][i] for i in idxs) * scale
        y1 = max(data["top"][i] + data["height"][i] for i in idxs) * scale
        out.append(Span(text=text, locator={"page": pno, "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
                                            "page_size": [round(page.rect.width, 1), round(page.rect.height, 1)]},
                        method="pdf-ocr"))
    return out


def _read_image(data: bytes) -> ReadResult:
    try:
        import pytesseract
        from PIL import Image
    except Exception as exc:
        raise UnreadableDocument("OCR is not available on this server") from exc
    text = pytesseract.image_to_string(Image.open(io.BytesIO(data)))
    spans = [Span(text=t.strip(), locator={"line": i + 1}, method="image-ocr") for i, t in enumerate(text.splitlines()) if t.strip()]
    if not spans:
        raise UnreadableDocument("No readable text was found in the image")
    return ReadResult(spans=spans, warnings=["Read with OCR; check figures against the image"])


def _read_xlsx(data: bytes) -> ReadResult:
    from openpyxl import load_workbook

    # Not read-only: hidden rows, columns, sheets and white or tiny fonts must be visible to us.
    wb = load_workbook(io.BytesIO(data), data_only=True)
    spans: list[Span] = []
    for ws in wb.worksheets:
        sheet_hidden = ws.sheet_state != "visible"
        for row in ws.iter_rows():
            cells = [c for c in row if c.value is not None and str(c.value).strip() != ""]
            if not cells:
                continue
            # One span per row: the label cells plus the value cells, each value cell located precisely.
            row_text = " | ".join(_cell_text(c) for c in cells)
            value_cell = next((c for c in reversed(cells) if _looks_numeric_or_money(c)), cells[-1])
            hidden = sheet_hidden or bool(ws.row_dimensions[value_cell.row].hidden) or any(
                ws.column_dimensions[c.column_letter].hidden or _xlsx_invisible(c) for c in cells)
            spans.append(Span(text=row_text,
                              locator={"sheet": ws.title, "cell": value_cell.coordinate, "row": value_cell.row,
                                       "cells": [c.coordinate for c in cells]},
                              method="xlsx-cell", hidden=hidden))
    if not spans:
        raise UnreadableDocument("The workbook has no readable cells")
    return ReadResult(spans=spans, pages=len(wb.worksheets))


def _xlsx_invisible(c) -> bool:
    f = c.font
    color = (getattr(f.color, "rgb", None) or "") if f and f.color else ""
    white = isinstance(color, str) and color.upper().endswith("FFFFFF")
    tiny = bool(f and f.sz and float(f.sz) < 2)
    return white or tiny


def _cell_text(c) -> str:
    v = c.value
    fmt = getattr(c, "number_format", "") or ""
    if isinstance(v, (int, float)):
        cur = "£" if "£" in fmt else "$" if "$" in fmt else "€" if "€" in fmt else "₹" if "₹" in fmt else ""
        return f"{cur}{v:,.2f}".replace(".00", "") if cur else f"{v:,}"
    return str(v).strip()


def _looks_numeric_or_money(c) -> bool:
    return isinstance(c.value, (int, float)) or bool(re.search(r"[£$€₹]\s?\d", str(c.value)))


def _read_docx(data: bytes) -> ReadResult:
    from docx import Document

    doc = Document(io.BytesIO(data))
    spans: list[Span] = []
    for i, p in enumerate(doc.paragraphs, start=1):
        if not p.text.strip():
            continue
        runs = p.runs or []
        hidden_txt = "".join(r.text for r in runs if _docx_invisible(r)).strip()
        visible_txt = "".join(r.text for r in runs if not _docx_invisible(r)).strip() if runs else p.text.strip()
        if visible_txt:
            spans.append(Span(text=visible_txt, locator={"paragraph": i}, method="docx-paragraph"))
        if hidden_txt:
            spans.append(Span(text=hidden_txt, locator={"paragraph": i, "part": "hidden"}, method="docx-paragraph", hidden=True))
    for t_i, table in enumerate(doc.tables, start=1):
        for r_i, row in enumerate(table.rows, start=1):
            text = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
            if text:
                hidden = any(_docx_invisible(r) for c in row.cells for p in c.paragraphs for r in p.runs if r.text.strip())
                spans.append(Span(text=text, locator={"table": t_i, "row": r_i}, method="docx-table", hidden=hidden))
    if not spans:
        raise UnreadableDocument("The document has no readable text")
    return ReadResult(spans=spans)


def _docx_invisible(run) -> bool:
    f = run.font
    if f.hidden:
        return True
    try:
        rgb = f.color.rgb if f.color is not None and f.color.type is not None else None
    except Exception:
        rgb = None
    if rgb is not None and str(rgb).upper() == "FFFFFF":
        return True
    return bool(f.size and f.size.pt < 2)


def _read_csv(data: bytes) -> ReadResult:
    text = data.decode("utf-8-sig", errors="strict")
    spans = []
    for r_i, row in enumerate(csv.reader(io.StringIO(text)), start=1):
        vals = [v.strip() for v in row if v.strip()]
        if vals:
            spans.append(Span(text=" | ".join(vals), locator={"row": r_i}, method="csv-row"))
    if not spans:
        raise UnreadableDocument("The CSV file is empty")
    return ReadResult(spans=spans)


def _read_text(data: bytes) -> ReadResult:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UnreadableDocument("The text is not valid UTF-8") from exc
    if text.lstrip().startswith(("From:", "Subject:", "To:")) and "\n\n" in text:
        # email: keep header lines too, but body lines are numbered from the start of the file
        pass
    spans = [Span(text=t.strip(), locator={"line": i}, method="text-line")
             for i, t in enumerate(text.splitlines(), start=1) if t.strip()]
    if not spans:
        raise UnreadableDocument("The text is empty")
    return ReadResult(spans=spans)
