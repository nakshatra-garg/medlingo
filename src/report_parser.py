"""
Report Parser Module for MedLingo AI.
Handles PDF and image parsing with OCR.
"""

import io
from typing import Optional


async def parse_report(content: bytes, filename: str) -> str:
    """
    Parse medical report from uploaded file.
    Supports PDF and image formats.
    """
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if extension == "pdf":
        return await _parse_pdf(content)
    elif extension in ("png", "jpg", "jpeg", "bmp", "tiff"):
        return await _parse_image(content)
    elif extension in ("txt", "text"):
        return content.decode("utf-8", errors="ignore")
    else:
        raise ValueError(f"Unsupported file format: .{extension}. Supported: PDF, PNG, JPG, TXT")


async def _parse_pdf(content: bytes) -> str:
    """Extract text from PDF using pdfplumber."""
    import pdfplumber

    text_parts = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

            # Also try extracting tables
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    if row:
                        text_parts.append(" | ".join(str(cell) for cell in row if cell))

    full_text = "\n".join(text_parts)

    # If PDF text extraction yielded very little, it might be a scanned PDF
    if len(full_text.strip()) < 50:
        # Fall back to OCR on rendered pages
        return await _ocr_pdf(content)

    return full_text


async def _ocr_pdf(content: bytes) -> str:
    """OCR a scanned PDF by rendering pages to images."""
    import fitz  # PyMuPDF

    doc = fitz.open(stream=content, filetype="pdf")
    text_parts = []

    for page in doc:
        # Render page to image
        pix = page.get_pixmap(dpi=300)
        img_bytes = pix.tobytes("png")
        page_text = await _parse_image(img_bytes)
        text_parts.append(page_text)

    return "\n\n".join(text_parts)


async def _parse_image(content: bytes) -> str:
    """Extract text from image using Tesseract OCR."""
    import pytesseract
    from PIL import Image

    image = Image.open(io.BytesIO(content))

    # Pre-process for better OCR
    if image.mode != "RGB":
        image = image.convert("RGB")

    text = pytesseract.image_to_string(image, lang="eng")
    return text.strip()
