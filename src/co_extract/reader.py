"""Read a PDF or text file into pages of text plus a rendered image of each page."""
import base64
import io
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

MAX_IMAGE_PAGES = 15   # pages sent as images; longer files are flagged for review
MAX_SIDE_PX = 1600     # long side of a page image, to keep requests a reasonable size


class ReadError(Exception):
    pass


@dataclass
class Page:
    number: int
    text: str
    scanned: bool = False      # text (if any) came from OCR, so it may be wrong
    image: str | None = None   # base64 JPEG


@dataclass
class Document:
    pages: list[Page]
    warnings: list[str] = field(default_factory=list)

    @property
    def text(self):
        return "\n".join(p.text for p in self.pages)

    @property
    def has_images(self):
        return any(p.image for p in self.pages)


def load(path):
    if str(path) == "-":
        data = sys.stdin.buffer.read()
    else:
        try:
            data = Path(path).read_bytes()
        except OSError as e:
            raise ReadError(f"cannot read {path}: {e.strerror}") from e
    if data[:1024].lstrip().startswith(b"%PDF"):
        return _load_pdf(data)
    if b"\x00" in data[:4096]:
        raise ReadError("unsupported file: expected a PDF or plain text")
    text = data.decode("utf-8-sig", errors="replace").strip()
    if not text:
        raise ReadError("the document is empty")
    return Document([Page(1, text)])


def _load_pdf(data):
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        raise ReadError(f"cannot open PDF (damaged or password protected): {e}") from e
    try:
        pdf.init_forms()  # so filled-in form fields are drawn
        pages = []
        for i in range(len(pdf)):
            page = pdf[i]
            # Merge typed-in form boxes into the page. Otherwise their text is invisible to us.
            if pdfium_c.FPDFPage_Flatten(page.raw, pdfium_c.FLAT_NORMALDISPLAY) == pdfium_c.FLATTEN_SUCCESS:
                page = pdf[i]
            text = page.get_textpage().get_text_range().replace("\r\n", "\n")
            pages.append(Page(i + 1, text, scanned=_is_scanned(page)))
        doc = Document(pages)
        if not pages:
            raise ReadError("the PDF has no pages")
        chosen = _pages_to_draw(pages)
        if len(chosen) < len(pages):
            doc.warnings.append(f"only {len(chosen)} of {len(pages)} pages were sent as images")
        for p in chosen:
            p.image = _render(pdf[p.number - 1])
        return doc
    finally:
        pdf.close()


def _is_scanned(page):
    width, height = page.get_size()
    for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = obj.get_bounds() if hasattr(obj, "get_bounds") else obj.get_pos()
        if (right - left) * (top - bottom) > 0.5 * width * height:
            return True
    return False


def _pages_to_draw(pages):
    """All pages if few. Otherwise the first pages, then those most like a change order."""
    if len(pages) <= MAX_IMAGE_PAGES:
        return pages
    words = ("change order", "contract sum", "contract amount", "signature", "approved")

    def rank(p):
        low = p.text.lower()
        return (p.number > 2, -sum(w in low for w in words) - (len(low) < 50), p.number)

    return sorted(sorted(pages, key=rank)[:MAX_IMAGE_PAGES], key=lambda p: p.number)


def _render(page):
    scale = min(150 / 72, MAX_SIDE_PX / max(page.get_size()))
    image = page.render(scale=scale).to_pil().convert("RGB")
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()
