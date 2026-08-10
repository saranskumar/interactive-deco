"""
states/editor.py — Area Editor state.

User draws rectangles on the live camera feed, types a name,
and the area is saved as a preset in presets.json.

Controls
--------
Mouse drag   : draw a new area rectangle
ENTER        : confirm name and save area
BACKSPACE    : edit name character
D            : delete last saved area
R            : reset all areas (with confirmation)
SPACE / N    : go to Configurator state
Q            : quit
"""

import cv2
import numpy as np
import presets as ps
import renderer as R
from config import PRESETS_FILE


class EditorState:
    """State: draw ROIs and save them as named presets."""

    BINDS = [
        ("drag",       "Draw area"),
        ("ENTER",      "Save area"),
        ("BKSP",       "Edit name"),
        ("D",          "Delete last"),
        ("R",          "Reset all"),
        ("SPACE/N",    "→ Configurator"),
        ("Q",          "Quit"),
    ]

    def __init__(self):
        self.areas: list[dict] = ps.load_presets()
        self._drawing   = False
        self._ix = self._iy = 0
        self._current_rect: tuple | None = None
        self._pending_rect: tuple | None = None   # waiting for name input
        self._name_buf  = ""
        self._naming    = False
        self._next_state: str | None = None       # "config" | "quit" | None

    # ── Mouse callback (registered externally) ────────────────────────────────
    def mouse_callback(self, event, x, y, flags, param):
        if self._naming:
            return
        if event == cv2.EVENT_LBUTTONDOWN:
            self._drawing = True
            self._ix, self._iy = x, y
        elif event == cv2.EVENT_MOUSEMOVE and self._drawing:
            self._current_rect = (self._ix, self._iy, x, y)
        elif event == cv2.EVENT_LBUTTONUP:
            self._drawing = False
            rx = (self._ix, self._iy, x, y)
            x1, x2 = sorted([rx[0], rx[2]])
            y1, y2 = sorted([rx[1], rx[3]])
            if (x2 - x1) > 10 and (y2 - y1) > 10:
                self._pending_rect = (x1, y1, x2, y2)
                self._naming       = True
                self._name_buf     = ""
            self._current_rect = None

    # ── Key handler ───────────────────────────────────────────────────────────
    def handle_key(self, key: int) -> str | None:
        """Process *key* (waitKey result). Return next-state string or None."""
        if self._naming:
            if key == 13:   # ENTER — confirm
                ps.add_preset(self.areas, self._name_buf, self._pending_rect)
                ps.save_presets(self.areas)
                print(f"  ✔ Saved area: '{self._name_buf or 'Zone '+str(len(self.areas))}'")
                self._naming = self._pending_rect = False
                self._name_buf = ""
            elif key == 27:  # ESC — cancel
                self._naming = self._pending_rect = False
                self._name_buf = ""
            elif key == 8:   # BACKSPACE
                self._name_buf = self._name_buf[:-1]
            elif 32 <= key <= 126:
                self._name_buf += chr(key)
            return None

        if key == ord('d'):
            if self.areas:
                removed = self.areas.pop()
                ps.save_presets(self.areas)
                print(f"  ✖ Deleted area: {removed['name']}")
        elif key == ord('r'):
            self.areas.clear()
            ps.save_presets(self.areas)
            print("  ✖ All areas reset.")
        elif key in (ord(' '), ord('n'), 13):
            return "config"
        elif key == ord('q'):
            return "quit"
        return None

    # ── Draw ──────────────────────────────────────────────────────────────────
    def draw(self, frame: np.ndarray) -> np.ndarray:
        vis = frame.copy()

        # Saved areas
        for area in self.areas:
            x1, y1, x2, y2 = area["rect"]
            col = R.note_color(area["name"])
            R.draw_tile(vis, (x1, y1, x2, y2), area["name"], col)

        # In-progress drag
        if self._current_rect:
            rx1, ry1, rx2, ry2 = self._current_rect
            x1, x2 = sorted([rx1, rx2]);  y1, y2 = sorted([ry1, ry2])
            cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 255), 2)

        # Sidebar
        R.draw_sidebar(vis,
                       [a["name"] for a in self.areas],
                       "SAVED AREAS")

        # HUD
        R.draw_hud(vis, "AREA EDITOR",
                   f"{len(self.areas)} area(s) saved  |  file: {PRESETS_FILE}")
        R.draw_keybinds(vis, self.BINDS)

        # Name-input prompt
        if self._naming:
            R.text_input_prompt(vis, "Name this area:", self._name_buf)

        return vis
