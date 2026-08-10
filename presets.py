"""
presets.py — Load and save area presets + session configs to JSON.
"""

import json
import uuid
from pathlib import Path
from typing import Any

from config import PRESETS_FILE, SESSION_FILE


# ─── Types ────────────────────────────────────────────────────────────────────
# Area preset:  {"id": str, "name": str, "rect": [x1,y1,x2,y2]}
# Tile config:  {"tile_id": int, "area_id": str, "note": str, "freq": float}


# ─── Presets ──────────────────────────────────────────────────────────────────

def load_presets(path: str = PRESETS_FILE) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text())
        return data.get("areas", [])
    except Exception:
        return []


def save_presets(areas: list[dict], path: str = PRESETS_FILE) -> None:
    Path(path).write_text(json.dumps({"areas": areas}, indent=2))


def add_preset(areas: list[dict], name: str, rect: tuple[int,int,int,int]) -> dict:
    """Create and append a new area preset, return it."""
    entry = {
        "id":   str(uuid.uuid4())[:8],
        "name": name.strip() or f"Zone {len(areas)+1}",
        "rect": list(rect),
    }
    areas.append(entry)
    return entry


def delete_preset(areas: list[dict], area_id: str) -> None:
    for i, a in enumerate(areas):
        if a["id"] == area_id:
            areas.pop(i)
            return


# ─── Session ──────────────────────────────────────────────────────────────────

def load_session(path: str = SESSION_FILE) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text())
        return data.get("tiles", [])
    except Exception:
        return []


def save_session(tiles: list[dict], path: str = SESSION_FILE) -> None:
    Path(path).write_text(json.dumps({"tiles": tiles}, indent=2))
