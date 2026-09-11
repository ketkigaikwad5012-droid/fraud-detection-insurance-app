import os
import shutil
from pathlib import Path

import fitz
from PIL import Image
import pytesseract


def _configure_tesseract() -> None:
    """Configure Tesseract from the environment or standard Windows locations."""
    configured_path = os.getenv("TESSERACT_CMD")
    candidates = [
        configured_path,
        shutil.which("tesseract"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]

    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            pytesseract.pytesseract.tesseract_cmd = str(candidate)
            return

    raise RuntimeError(
        "Tesseract OCR is required for scanned PDFs. "
        "Install it with `winget install --id UB-Mannheim.TesseractOCR --exact`, "
        "or set TESSERACT_CMD to the full path of tesseract.exe."
    )


def extract_pdf_text(pdf_path: str) -> str:
    """Extract embedded PDF text, using Tesseract for scanned pages."""
    document = fitz.open(pdf_path)
    pages = []
    try:
        for page in document:
            text = page.get_text("text").strip()
            if not text:
                _configure_tesseract()
                pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
                text = pytesseract.image_to_string(image).strip()
            if text:
                pages.append(text)
    finally:
        document.close()
    return "\n\n".join(pages).strip()
