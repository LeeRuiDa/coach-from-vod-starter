from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Optional

EventType = Literal["spike_planted", "spike_defused", "multikill"]


@dataclass
class Event:
    type: str
    t_start: float
    t_end: float
    confidence: float = 1.0
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EventFile:
    video_id: str
    fps: float
    duration_sec: float
    events: List[Event]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "video_id": self.video_id,
            "fps": self.fps,
            "duration_sec": self.duration_sec,
            "events": [e.to_dict() for e in self.events],
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "EventFile":
        events = [Event(**e) for e in (d.get("events") or [])]
        return EventFile(
            video_id=str(d.get("video_id", "")),
            fps=float(d.get("fps", 0.0)),
            duration_sec=float(d.get("duration_sec", 0.0)),
            events=events,
        )
