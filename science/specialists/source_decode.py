"""Bounded document decoding extracted from the SCI source loader."""
import io,importlib
from html.parser import HTMLParser
MAX_CHARS=100_000
MAX_BYTES=50*1024*1024

def bounded_text(text: str) -> str:
    if not text.strip():
        raise ValueError("No readable text found. Paste the relevant text instead.")
    if len(text) > MAX_CHARS:
        raise ValueError("Source exceeds 100,000 characters. Provide a smaller excerpt; nothing was truncated.")
    return text

def pdf_text(data: bytes) -> str:
    # Bypass read_file's auto-install/hosted-OCR wrapper, not its converter.
    try:
        anydoc = importlib.import_module("anydoc")
    except ImportError as exc:
        raise ValueError("PDF extraction needs the optional doc-extract dependency. Paste text instead; no dependency was installed.") from exc
    with tempfile.TemporaryDirectory(prefix="skill-add-pdf-") as directory:
        path = Path(directory) / "source.pdf"
        path.write_bytes(data)
        try:
            text = anydoc.to_markdown(str(path), ocr="reject")
        except Exception as exc:
            raise ValueError("PDF could not be extracted locally. Scanned/encrypted PDFs are unsupported; paste text instead.") from exc
    if "NEEDS OCR" in text or "NEEDS-OCR" in text:
        raise ValueError("PDF has scanned pages. Provide a text-only source instead.")
    return bounded_text(text)

class _PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        elif tag in {"p", "br", "div", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)
