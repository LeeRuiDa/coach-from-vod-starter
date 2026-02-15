from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class PlayerIdentity:
    """Placeholder to identify the POV player (IGN) for kill/death attribution."""

    ign: Optional[str] = None


def detect_player_identity_from_hud(*args, **kwargs) -> PlayerIdentity:
    """Stub.

    TODO:
      - detect IGN in kill feed or HUD nameplate
      - support OCR + template-based detection
      - persist identity per video and use in event typing (kill_by_me vs death_of_me)

    Why this matters:
      Generic video models often confuse "I killed" vs "I died". HUD parsing solves that.
    """
    return PlayerIdentity(ign=None)
