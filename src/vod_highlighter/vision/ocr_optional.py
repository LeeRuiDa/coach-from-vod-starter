from __future__ import annotations

import logging
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def ocr_text(bgr: np.ndarray) -> Optional[str]:
    """Extract text using pytesseract if installed.

    This function is intentionally optional: code runs without pytesseract installed.
    """
    try:
        import pytesseract  # type: ignore
    except Exception:
        logger.debug("pytesseract not available; OCR disabled.")
        return None

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    # Light preprocessing: upscale + threshold
    gray = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    config = "--psm 6"
    text = pytesseract.image_to_string(th, config=config)
    text = (text or "").strip()
    return text if text else None
