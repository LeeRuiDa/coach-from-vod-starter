from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class MatchMetadata:
    """Structured match metadata.

    For MVP, manual entry only. Later: link to tracker sites or match APIs (optional).
    """

    map_name: Optional[str] = None
    rank: Optional[str] = None
    notes: Optional[str] = None
    extra: Dict[str, str] = None  # type: ignore


def create_metadata_manual(map_name: str | None = None, rank: str | None = None, notes: str | None = None) -> MatchMetadata:
    return MatchMetadata(map_name=map_name, rank=rank, notes=notes, extra={})
