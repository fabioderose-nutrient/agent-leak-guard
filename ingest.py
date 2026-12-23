"""Read the PDF attachments on this machine. Scans go through OCR with Tesseract.

The text goes to samples/extracted, which is in the repository: you only need this step for new documents.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import pypdfium2 as pdfium

SAMPLES = Path(__file__).resolve().parent / "samples"


def ocr(page) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp) / "page.png"
        page.render(scale=300 / 72).to_pil().save(image)
        return subprocess.run(["tesseract", str(image), "-", "--psm", "6"], capture_output=True, text=True, check=True).stdout


def read(path: Path) -> str:
    pages = []
    with pdfium.PdfDocument(path) as pdf:
        for page in pdf:
            text = page.get_textpage().get_text_bounded()
            pages.append(text if sum(c.isalnum() for c in text) >= 40 else ocr(page))  # no text layer: a scan
    lines = [re.sub(r" {2,}", " ", line).strip() for line in "\n".join(pages).splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


if __name__ == "__main__":
    (SAMPLES / "extracted").mkdir(exist_ok=True)
    for pdf in sorted((SAMPLES / "documents").glob("*.pdf")):
        text = read(pdf)
        (SAMPLES / "extracted" / f"{pdf.name}.txt").write_text(text)
        print(f"{pdf.name}: {len(text)} characters")
