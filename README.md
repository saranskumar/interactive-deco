# Interactive Deco 🎹

Native PyQt6 Motion-Reactive Tile Piano — wave your hand over camera zones to play musical notes.

---

## 🚀 Quick Start

### 1. Installation
Install the dependencies:

```bash
pip install -r requirements.txt
```

---

### 2. Running the Desktop Application

Launch the native GUI app:

```bash
python main.py
```

---

## 🏗️ Architecture Overview

Interactive Deco runs as a single **native desktop application** built with **PyQt6**, **OpenCV**, and **Pygame**:

```
interactive_deco/
├── main.py              # Application entry point (QApplication, QThreads)
├── config.py            # Dataclasses & JSON persistence (presets.json, session.json)
├── camera.py            # CameraStream QThread (OpenCV capture -> Qt signals)
├── motion.py            # MotionDetector QThread (Frame diffs & threshold signals)
├── audio.py             # AudioEngine (cosine-enveloped sine synthesis & Pygame playback)
├── constants.py         # Frequencies, thresholds, color palettes, QSS dark theme
└── ui/
    ├── main_window.py   # QMainWindow (Navbar, Mode tabs, Camera selector, Status bar)
    ├── video_widget.py  # QWidget video stream & interactive QPainter overlay rendering
    ├── zone_panel.py    # Side panel for listing, renaming, deleting, clearing zones
    └── tile_panel.py    # Side panel for mapping notes (C4–B7) to zones
```

---

## 🎮 Workflow

1. **🗺 Zones Tab**: Drag rectangles directly on the camera feed to define interactive zones.
2. **🎛 Tiles Tab**: Assign musical notes (C4–B7 octaves) to each zone. Use **⚡ 3x4 Grid** for instant setup.
3. **▶ Play Tab**: Move in front of the camera — motion triggers Pygame audio tones and smooth QPainter glowing visual feedback on the camera feed.
