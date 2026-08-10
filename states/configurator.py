"""
states/configurator.py — Tile Configurator state.

User chooses:
  1. How many tiles (1–24)
  2. Which saved area each tile maps to
  3. Which note (tone) each tile plays

Navigation
----------
UP / DOWN arrows  : move selection cursor
LEFT / RIGHT      : cycle area or note for current tile slot
+  /  -           : increase / decrease tile count
ENTER / SPACE     : confirm and go to Play state
E                 : back to Editor
Q                 : quit
"""

import cv2
import numpy as np

import presets as ps
import renderer as R
from config import ALL_NOTES, SESSION_FILE


class ConfiguratorState:
    """State: assign areas + tones to each tile slot."""

    BINDS = [
        ("↑ / ↓",   "Select tile"),
        ("← / →",   "Cycle area / note"),
        ("TAB",      "Switch col (area↔note)"),
        ("+ / -",    "Add / remove tile"),
        ("ENTER",    "→ Play"),
        ("E",        "→ Editor"),
        ("Q",        "Quit"),
    ]

    def __init__(self, areas: list[dict] | None = None):
        self.areas: list[dict] = areas or ps.load_presets()
        self.tiles: list[dict] = ps.load_session()
        self._note_list   = ALL_NOTES            # [(label, freq), …]

        # Bootstrap tiles if session is empty or areas changed
        if not self.tiles:
            self._add_tile()

        self._cursor_row  = 0   # which tile is selected (0-indexed)
        self._cursor_col  = 0   # 0 = area column, 1 = note column

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _area_idx(self, tile: dict) -> int:
        for i, a in enumerate(self.areas):
            if a["id"] == tile.get("area_id"):
                return i
        return 0

    def _note_idx(self, tile: dict) -> int:
        for i, (label, _) in enumerate(self._note_list):
            if label == tile.get("note"):
                return i
        return 0

    def _add_tile(self):
        idx  = len(self.tiles)
        area = self.areas[idx % len(self.areas)] if self.areas else None
        note_label, note_freq = self._note_list[idx % len(self._note_list)]
        self.tiles.append({
            "tile_id":  idx,
            "area_id":  area["id"]   if area else "",
            "area_name": area["name"] if area else "—",
            "note":     note_label,
            "freq":     note_freq,
        })

    def _remove_tile(self):
        if len(self.tiles) > 1:
            self.tiles.pop()
            self._cursor_row = min(self._cursor_row, len(self.tiles) - 1)

    def _set_area(self, tile: dict, delta: int):
        if not self.areas:
            return
        i   = (self._area_idx(tile) + delta) % len(self.areas)
        area = self.areas[i]
        tile["area_id"]   = area["id"]
        tile["area_name"] = area["name"]

    def _set_note(self, tile: dict, delta: int):
        i = (self._note_idx(tile) + delta) % len(self._note_list)
        label, freq = self._note_list[i]
        tile["note"] = label
        tile["freq"] = freq

    # ── Key handler ───────────────────────────────────────────────────────────

    def handle_key(self, key: int) -> str | None:
        UP    = 82;  DOWN  = 84
        LEFT  = 81;  RIGHT = 83

        if key == UP:
            self._cursor_row = max(0, self._cursor_row - 1)
        elif key == DOWN:
            self._cursor_row = min(len(self.tiles) - 1, self._cursor_row + 1)
        elif key == 9:   # TAB
            self._cursor_col = 1 - self._cursor_col
        elif key == LEFT:
            t = self.tiles[self._cursor_row]
            if self._cursor_col == 0: self._set_area(t, -1)
            else:                      self._set_note(t, -1)
        elif key == RIGHT:
            t = self.tiles[self._cursor_row]
            if self._cursor_col == 0: self._set_area(t, +1)
            else:                      self._set_note(t, +1)
        elif key in (ord('+'), ord('=')):
            if len(self.tiles) < 24:
                self._add_tile()
                self._cursor_row = len(self.tiles) - 1
        elif key == ord('-'):
            self._remove_tile()
        elif key in (13, ord(' ')):
            # Renumber tile_ids
            for i, t in enumerate(self.tiles):
                t["tile_id"] = i
            ps.save_session(self.tiles)
            print(f"  ✔ Session saved: {len(self.tiles)} tile(s)")
            return "play"
        elif key == ord('e'):
            return "editor"
        elif key == ord('q'):
            return "quit"
        return None

    # ── Draw ──────────────────────────────────────────────────────────────────

    def draw(self, frame: np.ndarray) -> np.ndarray:
        vis = frame.copy()
        h, w = vis.shape[:2]

        # Draw assigned area footprints on the camera feed
        for i, tile in enumerate(self.tiles):
            area = next((a for a in self.areas if a["id"] == tile.get("area_id")), None)
            if area is None:
                continue
            x1, y1, x2, y2 = area["rect"]
            col    = R.note_color(tile["note"])
            active = (i == self._cursor_row)
            R.draw_tile(vis, (x1, y1, x2, y2), f"T{i+1}: {tile['note']}", col,
                        active=active, alpha=0.20)

        # ── Configuration table (right panel) ────────────────────────────────
        panel_x = max(w - 370, w // 2)
        R.overlay_rect(vis, panel_x, 0, w, h, (20, 20, 20), alpha=0.80)

        def px(col): return panel_x + (10 if col == 0 else 185)

        headers = ["AREA", "NOTE"]
        for ci, hdr in enumerate(headers):
            cv2.putText(vis, hdr, (px(ci), 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, R.ACCENT, 1, cv2.LINE_AA)

        for i, tile in enumerate(self.tiles):
            y   = 58 + i * 26
            sel = (i == self._cursor_row)

            area_text = tile.get("area_name", "—")[:18]
            note_text = tile.get("note", "—")
            col_area  = (0, 255, 180) if (sel and self._cursor_col == 0) else R.GREY
            col_note  = (0, 255, 180) if (sel and self._cursor_col == 1) else R.GREY

            prefix = "▶" if sel else f"{i+1:2}."
            cv2.putText(vis, prefix, (panel_x + 2, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, R.WHITE, 1, cv2.LINE_AA)
            cv2.putText(vis, area_text, (px(0), y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, col_area, 1, cv2.LINE_AA)
            cv2.putText(vis, note_text, (px(1), y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, col_note, 1, cv2.LINE_AA)

        cv2.putText(vis, f"Tiles: {len(self.tiles)}  [+/-]",
                    (panel_x + 10, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, R.GREY, 1, cv2.LINE_AA)

        R.draw_hud(vis, "CONFIGURATOR",
                   "TAB=switch col  ←→=change  ↑↓=select tile")
        R.draw_keybinds(vis, self.BINDS)
        return vis
