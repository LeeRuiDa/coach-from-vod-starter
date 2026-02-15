from __future__ import annotations

from vod_highlighter.config import update_hud_profiles
from vod_highlighter.vision.crops import Rect


def test_update_hud_profiles_preserves_other_profiles():
    raw = {
        "note": "keep",
        "profiles": {
            "1920x1080": {
                "width": 1920,
                "height": 1080,
                "regions": {
                    "center_banner": {"x": 1, "y": 2, "w": 3, "h": 4},
                    "top_bar": {"x": 0, "y": 0, "w": 1920, "h": 120},
                },
            },
            "2560x1440": {
                "width": 2560,
                "height": 1440,
                "regions": {"kill_feed": {"x": 10, "y": 20, "w": 30, "h": 40}},
            },
        },
    }
    regions = {"center_banner": Rect(x=10, y=20, w=30, h=40)}
    updated = update_hud_profiles(raw, "1920x1080", width=1920, height=1080, regions=regions)

    assert updated["note"] == "keep"
    assert updated["profiles"]["2560x1440"]["width"] == 2560
    assert updated["profiles"]["1920x1080"]["regions"]["center_banner"] == {
        "x": 10,
        "y": 20,
        "w": 30,
        "h": 40,
    }
    assert updated["profiles"]["1920x1080"]["regions"]["top_bar"] == {
        "x": 0,
        "y": 0,
        "w": 1920,
        "h": 120,
    }


def test_update_hud_profiles_creates_profiles_key():
    raw = {"meta": "x"}
    regions = {"center_banner": Rect(x=5, y=6, w=7, h=8)}
    updated = update_hud_profiles(raw, "1280x720", width=1280, height=720, regions=regions)

    assert updated["profiles"]["1280x720"]["width"] == 1280
    assert updated["profiles"]["1280x720"]["regions"]["center_banner"]["h"] == 8
