"""Lecture d'une photo de code : LLM vision (manuscrit) sinon Tesseract (code imprimé). Toujours confirmé par l'étudiant."""
from __future__ import annotations

import io

from .llm import llm


def read_image(data: bytes, media_type: str = "image/png") -> dict:
    text = llm.read_handwriting(data, media_type)
    if text:
        return {"text": text, "engine": "llm-vision", "warning": None}
    try:
        import pytesseract  # type: ignore
        from PIL import Image, ImageOps
        img = ImageOps.autocontrast(ImageOps.grayscale(Image.open(io.BytesIO(data))))
        if img.width < 1000:
            img = img.resize((img.width * 2, img.height * 2))
        text = pytesseract.image_to_string(img, config="--psm 6").rstrip()
        return {"text": text, "engine": "tesseract",
                "warning": "tesseract_printed_only"}
    except Exception:
        return {"text": "", "engine": None, "warning": "no_ocr"}
