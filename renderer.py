"""
renderer.py — All OpenCV drawing helpers: tiles, HUD, panels, text input prompt.
"""

import cv2
import numpy as np
from config import NOTE_COLORS_BGR, NOTE_NAMES


# ─── Colours ──────────────────────────────────────────────────────────────────
BLACK  = (0,   0,   0)
WHITE  = (255, 255, 255)
GREY   = (180, 180, 180)
DARK   = (30,  30,  30)
ACCENT = (0,   200, 120)   # green accent


# ─── Helpers ──────────────────────────────────────────────────────────────────

def note_color(note_name: str) -> tuple[int,int,int]:
    """Map a note name like 'C#4' → BGR color."""
    for i, n in enumerate(NOTE_NAMES):
        if note_name.startswith(n) and (i == len(NOTE_NAMES)-1 or not note_name.startswith(NOTE_NAMES[i+1])):
            return NOTE_COLORS_BGR[i % 12]
    return WHITE


def overlay_rect(img, x1, y1, x2, y2, color, alpha=0.35):
    """Semi-transparent filled rectangle."""
    sub = img[y1:y2, x1:x2]
    if sub.size == 0:
        return
    colored = np.full_like(sub, color)
    cv2.addWeighted(colored, alpha, sub, 1 - alpha, 0, sub)
    img[y1:y2, x1:x2] = sub


def draw_tile(img, rect, label: str, color, active: bool = False,
              alpha: float = 0.25):
    x1, y1, x2, y2 = rect
    fill_alpha = 0.55 if active else alpha
    overlay_rect(img, x1, y1, x2, y2, color, fill_alpha)
    thickness = 3 if active else 1
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
    # Note label
    cv2.putText(img, label, (x1 + 6, y1 + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1, cv2.LINE_AA)


def draw_hud(img, mode: str, extra: str = ""):
    """Top-left mode indicator."""
    cv2.putText(img, f"MODE: {mode}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, ACCENT, 2, cv2.LINE_AA)
    if extra:
        cv2.putText(img, extra, (10, 58),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREY, 1, cv2.LINE_AA)


def draw_keybinds(img, binds: list[tuple[str,str]]):
    """Bottom-left key-bind legend."""
    h = img.shape[0]
    y = h - len(binds) * 22 - 10
    for key, desc in binds:
        cv2.putText(img, f"[{key}] {desc}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, GREY, 1, cv2.LINE_AA)
        y += 22


def draw_sidebar(img, items: list[str], title: str,
                 selected_idx: int = -1, x_offset: int = 900):
    """Right-side panel listing items."""
    w = img.shape[1]
    overlay_rect(img, x_offset, 0, w, img.shape[0], DARK, alpha=0.75)
    cv2.putText(img, title, (x_offset + 10, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, ACCENT, 2, cv2.LINE_AA)
    for i, text in enumerate(items):
        y = 55 + i * 28
        color = (0, 255, 180) if i == selected_idx else GREY
        cv2.putText(img, f"{i+1}. {text}", (x_offset + 10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, color, 1, cv2.LINE_AA)


def text_input_prompt(img, prompt: str, current: str):
    """Draw a centered text-input banner on the frame."""
    h, w = img.shape[:2]
    cv2.rectangle(img, (w//4, h//2 - 50), (3*w//4, h//2 + 50), DARK, -1)
    cv2.rectangle(img, (w//4, h//2 - 50), (3*w//4, h//2 + 50), ACCENT, 2)
    cv2.putText(img, prompt, (w//4 + 10, h//2 - 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, WHITE, 1, cv2.LINE_AA)
    cv2.putText(img, current + "|", (w//4 + 10, h//2 + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, ACCENT, 2, cv2.LINE_AA)
