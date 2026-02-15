from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    def as_slice(self) -> tuple[slice, slice]:
        return slice(self.y, self.y + self.h), slice(self.x, self.x + self.w)


def crop(img_bgr: np.ndarray, rect: Rect) -> np.ndarray:
    """Crop a BGR image using a Rect."""
    ys, xs = rect.as_slice()
    return img_bgr[ys, xs]
