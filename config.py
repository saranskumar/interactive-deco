"""
config.py — Configuration management and JSON persistence for Interactive Deco
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List

from constants import ALL_NOTES, NATIVE_H, NATIVE_W

PRESETS_FILE = Path(__file__).parent / "presets.json"
SESSION_FILE = Path(__file__).parent / "session.json"


@dataclass
class Zone:
    id: str
    name: str
    rect: List[int]   # [x1, y1, x2, y2]


@dataclass
class Tile:
    tile_id: int
    area_id: str
    area_name: str = ""
    note: str = "C4"
    freq: float = 261.63


class ConfigManager:
    def __init__(self):
        self.presets: List[Zone] = []
        self.tiles: List[Tile] = []
        self.load_all()

    def load_all(self):
        self.load_presets()
        self.load_session()

    def load_presets(self):
        try:
            if PRESETS_FILE.exists():
                data = json.loads(PRESETS_FILE.read_text())
                self.presets = [
                    Zone(id=z["id"], name=z["name"], rect=z["rect"])
                    for z in data.get("areas", [])
                ]
            else:
                self.presets = []
        except Exception as e:
            print(f"Error loading presets: {e}")
            self.presets = []

    def save_presets(self):
        try:
            data = {"areas": [asdict(z) for z in self.presets]}
            PRESETS_FILE.write_text(json.dumps(data, indent=2))
        except Exception as e:
            print(f"Error saving presets: {e}")

    def load_session(self):
        try:
            if SESSION_FILE.exists():
                data = json.loads(SESSION_FILE.read_text())
                self.tiles = [
                    Tile(
                        tile_id=t.get("tile_id", idx),
                        area_id=t.get("area_id", ""),
                        area_name=t.get("area_name", ""),
                        note=t.get("note", "C4"),
                        freq=t.get("freq", 261.63),
                    )
                    for idx, t in enumerate(data.get("tiles", []))
                ]
            else:
                self.tiles = []
        except Exception as e:
            print(f"Error loading session: {e}")
            self.tiles = []

    def save_session(self):
        try:
            data = {"tiles": [asdict(t) for t in self.tiles]}
            SESSION_FILE.write_text(json.dumps(data, indent=2))
        except Exception as e:
            print(f"Error saving session: {e}")

    def save_all(self):
        self.save_presets()
        self.save_session()

    def auto_grid_3x4(self):
        """Generates a 3x4 layout with 12 chromatic tiles automatically."""
        self.presets.clear()
        self.tiles.clear()
        rows, cols = 3, 4
        cw = int(NATIVE_W / cols)
        ch = int(NATIVE_H / rows)
        n = 0
        for r in range(rows):
            for c in range(cols):
                zid = f"grid_{r}_{c}"
                name = f"Zone {r + 1}x{c + 1}"
                rect = [c * cw + 12, r * ch + 12, (c + 1) * cw - 12, (r + 1) * ch - 12]
                zone = Zone(id=zid, name=name, rect=rect)
                self.presets.append(zone)

                note_info = ALL_NOTES[n % len(ALL_NOTES)]
                tile = Tile(
                    tile_id=n,
                    area_id=zid,
                    area_name=name,
                    note=note_info["label"],
                    freq=note_info["freq"],
                )
                self.tiles.append(tile)
                n += 1
        self.save_all()
