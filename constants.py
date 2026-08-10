"""
constants.py — Configuration and constants for Interactive Deco (PyQt6)
"""

from PyQt6.QtGui import QColor

# ── Application Metadata ──────────────────────────────────────────────────────
APP_NAME = "Interactive Deco"
APP_SUBTITLE = "Motion-Reactive Tile Piano"

# ── Resolution & Video ───────────────────────────────────────────────────────
NATIVE_W = 1280
NATIVE_H = 720
STREAM_FPS = 30

# ── Audio & Motion Parameters ────────────────────────────────────────────────
SAMPLE_RATE = 44100
VOLUME = 0.4
TONE_DURATION = 0.6
MOTION_THRESHOLD = 1500
COOLDOWN_SECONDS = 0.55
DIFF_THRESHOLD = 25
BLUR_KERNEL = (7, 7)
SMOOTHING_WINDOW = 3

# ── Note Definitions ─────────────────────────────────────────────────────────
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

OCTAVES = {
    4: [261.63, 277.18, 293.66, 311.13, 329.63, 349.23, 369.99, 392.00, 415.30, 440.00, 466.16, 493.88],
    5: [523.25, 554.37, 587.33, 622.25, 659.26, 698.46, 739.99, 783.99, 830.61, 880.00, 932.33, 987.77],
    6: [1046.50, 1108.73, 1174.66, 1244.51, 1318.51, 1396.91, 1479.98, 1567.98, 1661.22, 1760.00, 1864.66, 1975.53],
    7: [2093.00, 2217.46, 2349.32, 2489.02, 2637.02, 2793.83, 2959.96, 3135.96, 3322.44, 3520.00, 3729.31, 3951.07],
}

ALL_NOTES = []
for oct_num in [4, 5, 6, 7]:
    for idx, name in enumerate(NOTE_NAMES):
        ALL_NOTES.append({
            "label": f"{name}{oct_num}",
            "freq": OCTAVES[oct_num][idx]
        })

# ── Palette Colors (Qt QColor) ────────────────────────────────────────────────
ZONE_COLORS = [
    QColor(255, 59, 85),   QColor(255, 98, 48),   QColor(255, 149, 0),
    QColor(255, 208, 0),  QColor(61, 220, 132),  QColor(0, 201, 167),
    QColor(0, 176, 255),  QColor(41, 121, 255),  QColor(124, 77, 255),
    QColor(213, 0, 249),  QColor(255, 26, 140),  QColor(255, 59, 85)
]

# ── Qt QSS Dark Stylesheet ────────────────────────────────────────────────────
MAIN_QSS = """
QMainWindow {
    background-color: #0d0f12;
    color: #e0e6ed;
}

QWidget {
    font-family: 'Segoe UI', SF Pro Display, system-ui, sans-serif;
    color: #e0e6ed;
}

/* Navbar & Panels */
#headerBar {
    background-color: #14171d;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    padding: 6px 12px;
}

#sidePanel {
    background-color: #14171d;
    border-left: 1px solid rgba(255, 255, 255, 0.08);
    min-width: 320px;
    max-width: 360px;
}

#statusBar {
    background-color: #0a0b0e;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    color: #8a96a3;
    font-size: 12px;
}

/* Mode Buttons / Tabs */
QPushButton.modeBtn {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
    font-size: 13px;
    color: #8a96a3;
}
QPushButton.modeBtn:hover {
    background-color: rgba(255, 255, 255, 0.05);
    color: #ffffff;
}
QPushButton.modeBtn:checked {
    background-color: rgba(0, 229, 160, 0.15);
    border: 1px solid #00e5a0;
    color: #00e5a0;
}

/* Action Buttons */
QPushButton.actionBtn {
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 12px;
}
QPushButton.actionBtn:hover {
    background-color: rgba(255, 255, 255, 0.12);
    border-color: rgba(255, 255, 255, 0.25);
}
QPushButton.accentBtn {
    background-color: #00e5a0;
    color: #0a0b0e;
    border: none;
    font-weight: 700;
}
QPushButton.accentBtn:hover {
    background-color: #00ffb3;
}
QPushButton.dangerBtn {
    background-color: rgba(255, 64, 96, 0.15);
    border: 1px solid rgba(255, 64, 96, 0.35);
    color: #ff4060;
}
QPushButton.dangerBtn:hover {
    background-color: rgba(255, 64, 96, 0.25);
}

/* Dropdowns & LineEdits */
QComboBox, QLineEdit {
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 6px;
    padding: 5px 10px;
    color: #ffffff;
    font-size: 12px;
}
QComboBox:hover, QLineEdit:hover {
    border-color: rgba(255, 255, 255, 0.25);
}
QComboBox QAbstractItemView {
    background-color: #181c24;
    selection-background-color: #00e5a0;
    selection-color: #000000;
}

/* Scroll Areas & Lists */
QScrollArea {
    border: none;
    background-color: transparent;
}
"""
