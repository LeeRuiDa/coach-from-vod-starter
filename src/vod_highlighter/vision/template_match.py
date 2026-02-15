from __future__ import annotations

import logging
import pathlib
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TemplateResult:
    score: float
    location: tuple[int, int]  # top-left in target


def load_template_gray(path: pathlib.Path) -> Optional[np.ndarray]:
    if not path.exists():
        return None
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return None
    return img


def match_template_normcorr(target_bgr: np.ndarray, template_gray: np.ndarray) -> TemplateResult:
    """Return normalized correlation score and location."""
    target = cv2.cvtColor(target_bgr, cv2.COLOR_BGR2GRAY)
    res = cv2.matchTemplate(target, template_gray, cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
    return TemplateResult(score=float(max_val), location=(int(max_loc[0]), int(max_loc[1])))
