"""
states/player.py — Play state.

For each tile:
  - Motion detection on its assigned area rect
  - Trigger the tile's assigned tone + visual glow effect
  - Cooldown per tile

Controls
--------
C / SPACE  : back to Configurator
E          : back to Editor
Q          : quit
"""

import time
from collections import deque

import cv2
import numpy as np

import renderer as R
from audio import get_sound
from config import (
    MOTION_THRESHOLD, COOLDOWN_SECONDS,
    BLUR_KERNEL, DIFF_THRESHOLD, SMOOTHING_WINDOW,
)
import presets as ps


class PlayerState:
    """State: motion-reactive tile playback."""

    BINDS = [
        ("C / SPACE", "→ Configurator"),
        ("E",         "→ Editor"),
        ("Q",         "Quit"),
    ]

    def __init__(self, tiles: list[dict], areas: list[dict] | None = None):
        self.tiles  = tiles
        self.areas  = {a["id"]: a for a in (areas or ps.load_presets())}

        # Per-tile state
        n = len(tiles)
        self._last_triggered: list[float]         = [0.0] * n
        self._motion_history: list[deque]          = [deque(maxlen=SMOOTHING_WINDOW) for _ in range(n)]
        self._glow_timer:     list[float]          = [0.0] * n   # seconds remaining for glow

        self._prev_gray: np.ndarray | None = None

    # ── Key handler ───────────────────────────────────────────────────────────

    def handle_key(self, key: int) -> str | None:
        if key in (ord('c'), ord(' ')):
            return "config"
        if key == ord('e'):
            return "editor"
        if key == ord('q'):
            return "quit"
        return None

    # ── Frame processor ───────────────────────────────────────────────────────

    def process(self, frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, BLUR_KERNEL, 0)

        if self._prev_gray is None:
            self._prev_gray = gray.copy()
            return frame

        diff  = cv2.absdiff(self._prev_gray, gray)
        _, motion_mask = cv2.threshold(diff, DIFF_THRESHOLD, 255, cv2.THRESH_BINARY)
        self._prev_gray = gray.copy()

        now = time.time()
        vis = frame.copy()

        for i, tile in enumerate(self.tiles):
            area = self.areas.get(tile.get("area_id", ""))
            if area is None:
                continue
            x1, y1, x2, y2 = area["rect"]
            # Clamp to frame
            fh, fw = frame.shape[:2]
            x1c, y1c = max(0, x1), max(0, y1)
            x2c, y2c = min(fw, x2), min(fh, y2)
            if x2c <= x1c or y2c <= y1c:
                continue

            roi_mask   = motion_mask[y1c:y2c, x1c:x2c]
            motion_sum = int(np.sum(roi_mask) / 255)
            self._motion_history[i].append(motion_sum)
            smooth     = int(np.mean(self._motion_history[i]))

            triggered  = False
            can_fire   = (now - self._last_triggered[i]) >= COOLDOWN_SECONDS
            if smooth > MOTION_THRESHOLD and can_fire:
                triggered                  = True
                self._last_triggered[i]    = now
                self._glow_timer[i]        = 0.4          # glow for 400 ms
                get_sound(tile["freq"]).play()

            # Decay glow timer
            if self._glow_timer[i] > 0:
                self._glow_timer[i] = max(0.0, self._glow_timer[i] - 1 / 30)

            # Visual glow & blink animation
            glow      = self._glow_timer[i] > 0
            blink     = glow and (int((0.4 - self._glow_timer[i]) * 40) % 4 < 2)
            col       = R.note_color(tile["note"])
            alpha_val = 0.70 if blink else (0.25 if glow else max(0.08, smooth / (MOTION_THRESHOLD * 4)))
            R.draw_tile(vis, (x1, y1, x2, y2),
                        f"{tile['note']}",
                        col, active=blink or glow, alpha=alpha_val)

            # Motion heat bar (left edge of tile)
            bar_h  = int((y2 - y1) * min(1.0, smooth / (MOTION_THRESHOLD * 2)))
            if bar_h > 0:
                cv2.rectangle(vis, (x1, y2 - bar_h), (x1 + 4, y2), col, -1)

        R.draw_hud(vis, "PLAY",
                   f"{len(self.tiles)} tile(s) active")
        R.draw_keybinds(vis, self.BINDS)
        return vis
