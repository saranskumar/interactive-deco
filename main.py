"""
main.py — Interactive Deco: Motion Piano & MP3 Song Section Trigger
───────────────────────────────────────────────────────────────────
Features:
 • Draw interactive camera keys/zones
 • Assign Synth Tones (C4-B7) OR Custom MP3/WAV Song Clips
 • Set MP3 Start Time (seconds) and Duration (seconds) to play exact song sections
 • Name each section (e.g. "Chorus Drop", "Drum Loop", "Piano Intro")
 • Test audio snippets with 1-click preview
 • Play Mode: Motion over camera zone triggers the note or MP3 clip!
"""

import json
import math
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np
import pygame
from PyQt6.QtCore import QPoint, QRect, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDoubleSpinBox, QFileDialog,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton, QRadioButton,
    QScrollArea, QStackedLayout, QStatusBar, QTextEdit, QVBoxLayout, QWidget
)

# Suppress OpenCV warning spam
os.environ["OPENCV_LOG_LEVEL"] = "OFF"
os.environ["OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS"] = "0"

# ── Constants ─────────────────────────────────────────────────────────────────
NATIVE_W = 1280
NATIVE_H = 720
STREAM_FPS = 30
SAMPLE_RATE = 44100
VOLUME = 0.5
MOTION_THRESHOLD = 1500
COOLDOWN_SECONDS = 0.55
DIFF_THRESHOLD = 25
BLUR_KERNEL = (7, 7)
SMOOTHING_WINDOW = 3

CONFIG_FILE = Path(__file__).parent / "session.json"

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
OCTAVES = {
    4: [261.63, 277.18, 293.66, 311.13, 329.63, 349.23, 369.99, 392.00, 415.30, 440.00, 466.16, 493.88],
    5: [523.25, 554.37, 587.33, 622.25, 659.26, 698.46, 739.99, 783.99, 830.61, 880.00, 932.33, 987.77],
    6: [1046.50, 1108.73, 1174.66, 1244.51, 1318.51, 1396.91, 1479.98, 1567.98, 1661.22, 1760.00, 1864.66, 1975.53],
}

ALL_NOTES = []
for oct_num in [4, 5, 6]:
    for idx, name in enumerate(NOTE_NAMES):
        ALL_NOTES.append({"label": f"{name}{oct_num}", "freq": OCTAVES[oct_num][idx]})

ZONE_COLORS = [
    QColor(255, 59, 85), QColor(255, 98, 48), QColor(255, 149, 0),
    QColor(255, 208, 0), QColor(61, 220, 132), QColor(0, 201, 167),
    QColor(0, 176, 255), QColor(41, 121, 255), QColor(124, 77, 255),
    QColor(213, 0, 249), QColor(255, 26, 140), QColor(255, 59, 85)
]


# ── Data Model ────────────────────────────────────────────────────────────────
@dataclass
class KeyConfig:
    id: str
    name: str
    rect: List[int]             # [x1, y1, x2, y2]
    sound_type: str = "tone"     # "tone" | "mp3"
    note: str = "C4"            # for synth tone
    freq: float = 261.63        # for synth tone
    file_path: str = ""         # for mp3
    start_sec: float = 0.0      # start section in seconds
    duration_sec: float = 2.0   # section duration in seconds


class ConfigManager:
    def __init__(self):
        self.keys: List[KeyConfig] = []
        self.load()

    def load(self):
        try:
            if CONFIG_FILE.exists():
                data = json.loads(CONFIG_FILE.read_text())
                self.keys = [KeyConfig(**k) for k in data.get("keys", [])]
            else:
                self.keys = []
        except Exception as e:
            print(f"Config load error: {e}")
            self.keys = []

    def save(self):
        try:
            data = {"keys": [asdict(k) for k in self.keys]}
            CONFIG_FILE.write_text(json.dumps(data, indent=2))
        except Exception as e:
            print(f"Config save error: {e}")

    def auto_grid_3x4(self):
        self.keys.clear()
        rows, cols = 3, 4
        cw = int(NATIVE_W / cols)
        ch = int(NATIVE_H / rows)
        n = 0
        for r in range(rows):
            for c in range(cols):
                kid = f"key_{r}_{c}"
                name = f"Key {r + 1}x{c + 1}"
                rect = [c * cw + 12, r * ch + 12, (c + 1) * cw - 12, (r + 1) * ch - 12]
                note_info = ALL_NOTES[n % len(ALL_NOTES)]
                key = KeyConfig(
                    id=kid, name=name, rect=rect,
                    sound_type="tone", note=note_info["label"], freq=note_info["freq"]
                )
                self.keys.append(key)
                n += 1
        self.save()


# ── Pygame Audio Engine (Tone & MP3 Slicing) ─────────────────────────────────
class AudioEngine:
    def __init__(self):
        self.active = False
        self.sounds_cache: dict = {}
        self._init_pygame()

    def _init_pygame(self):
        try:
            pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2)
            pygame.mixer.set_num_channels(16)
            self.active = True
            print("✔ Pygame Audio Engine ready.")
        except Exception as e:
            print(f"✖ Pygame audio init error: {e}")
            self.active = False

    def generate_synth_tone(self, freq: float, duration: float = 0.6) -> object:
        t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
        attack = int(0.08 * SAMPLE_RATE)
        decay = int(0.10 * SAMPLE_RATE)
        sustain = max(0, len(t) - attack - decay)

        env = np.concatenate([
            0.5 * (1 - np.cos(np.pi * np.linspace(0, 1, attack))),
            np.ones(sustain),
            0.5 * (1 + np.cos(np.pi * np.linspace(0, 1, decay))),
        ])[:len(t)]

        wave = (np.sin(2 * np.pi * freq * t) + 0.02 * np.sin(2 * np.pi * freq * 2 * t)) * env
        mx = np.max(np.abs(wave))
        if mx > 0:
            wave /= mx

        stereo = np.int16(wave * VOLUME * 32767)
        stereo = np.column_stack((stereo, stereo))
        return pygame.sndarray.make_sound(stereo)

    def load_mp3_section(self, file_path: str, start_sec: float, duration_sec: float) -> Optional[object]:
        if not file_path or not os.path.exists(file_path):
            return None
        cache_key = f"{file_path}:{start_sec}:{duration_sec}"
        if cache_key in self.sounds_cache:
            return self.sounds_cache[cache_key]

        try:
            sound = pygame.mixer.Sound(file_path)
            samples = pygame.sndarray.array(sound)

            start_idx = int(start_sec * SAMPLE_RATE)
            end_idx = int((start_sec + duration_sec) * SAMPLE_RATE)

            if len(samples) > 0:
                start_idx = max(0, min(len(samples) - 1, start_idx))
                end_idx = max(start_idx + 100, min(len(samples), end_idx))
                sliced_samples = samples[start_idx:end_idx]
                sliced_sound = pygame.sndarray.make_sound(sliced_samples)
                self.sounds_cache[cache_key] = sliced_sound
                return sliced_sound
            return sound
        except Exception as e:
            print(f"Error loading MP3 section ({file_path}): {e}")
            return None

    def play_key(self, key_cfg: KeyConfig):
        if not self.active:
            return
        try:
            if key_cfg.sound_type == "mp3":
                sound = self.load_mp3_section(key_cfg.file_path, key_cfg.start_sec, key_cfg.duration_sec)
                if sound:
                    sound.play()
                else:
                    print(f"MP3 file not found or invalid: {key_cfg.file_path}")
            else:
                freq_key = round(key_cfg.freq, 2)
                if freq_key not in self.sounds_cache:
                    self.sounds_cache[freq_key] = self.generate_synth_tone(key_cfg.freq)
                self.sounds_cache[freq_key].play()
        except Exception as e:
            print(f"Audio playback error: {e}")


# ── Camera Capture Thread ─────────────────────────────────────────────────────
class CameraStream(QThread):
    frame_ready = pyqtSignal(np.ndarray)

    def __init__(self):
        super().__init__()
        self._cap = None
        self.camera_idx = 0
        self.running = False

    def run(self):
        self.running = True
        self._auto_open()
        fail_count = 0

        while self.running:
            if not self._cap or not self._cap.isOpened():
                time.sleep(1.0)
                self._auto_open()
                continue

            ok, frame = self._cap.read()
            if not ok or frame is None:
                fail_count += 1
                if fail_count > 10:
                    self._auto_open()
                    fail_count = 0
                time.sleep(0.05)
                continue

            fail_count = 0
            # Force frame size to 1280x720 so hardware camera resolution (e.g. 640x480) matches ROI coordinates 1:1
            frame = cv2.resize(frame, (NATIVE_W, NATIVE_H))
            frame = cv2.flip(frame, 1)
            self.frame_ready.emit(frame)
            time.sleep(1 / STREAM_FPS)

        self._release()

    def _auto_open(self) -> bool:
        for idx in range(4):
            for backend in [cv2.CAP_MSMF, cv2.CAP_DSHOW, cv2.CAP_ANY]:
                try:
                    cap = cv2.VideoCapture(idx, backend)
                    if cap.isOpened():
                        ret, test_frame = cap.read()
                        if ret and test_frame is not None:
                            self._cap = cap
                            self.camera_idx = idx
                            print(f"✔ Camera opened on index {idx}")
                            return True
                        cap.release()
                except Exception:
                    pass
        return False

    def _release(self):
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def stop(self):
        self.running = False
        self.wait()


# ── Motion Detector Thread ───────────────────────────────────────────────────
class MotionDetector(QThread):
    motion_triggered = pyqtSignal(str, str)  # key_id, name

    def __init__(self, config_mgr, audio_engine):
        super().__init__()
        self.config_mgr = config_mgr
        self.audio_engine = audio_engine
        self.enabled = False
        self.running = False

        self._latest_frame = None
        self._prev_gray = None
        self._history: dict = {}
        self._cooldown: dict = {}

    def update_frame(self, frame: np.ndarray):
        self._latest_frame = frame

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        if not enabled:
            self._prev_gray = None

    def run(self):
        self.running = True

        while self.running:
            if not self.enabled or self._latest_frame is None:
                self._prev_gray = None
                time.sleep(0.08)
                continue

            try:
                frame = self._latest_frame.copy()
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray = cv2.GaussianBlur(gray, BLUR_KERNEL, 0)

                if self._prev_gray is None or self._prev_gray.shape != gray.shape:
                    self._prev_gray = gray
                    time.sleep(1 / STREAM_FPS)
                    continue

                diff = cv2.absdiff(self._prev_gray, gray)
                _, mask = cv2.threshold(diff, DIFF_THRESHOLD, 255, cv2.THRESH_BINARY)
                self._prev_gray = gray

                fh, fw = frame.shape[:2]
                now = time.time()

                for key_cfg in self.config_mgr.keys:
                    kid = key_cfg.id
                    x1, y1, x2, y2 = key_cfg.rect
                    x1c = int(max(0, x1)); x2c = int(min(fw, x2))
                    y1c = int(max(0, y1)); y2c = int(min(fh, y2))
                    if x2c <= x1c or y2c <= y1c:
                        continue

                    motion_px = int(mask[y1c:y2c, x1c:x2c].sum() / 255)
                    hist = self._history.setdefault(kid, collections.deque(maxlen=SMOOTHING_WINDOW))
                    hist.append(motion_px)
                    smooth = int(sum(hist) / len(hist))

                    area_size = (x2c - x1c) * (y2c - y1c)
                    thresh = min(MOTION_THRESHOLD, max(200, int(area_size * 0.06)))

                    if smooth > thresh and (now - self._cooldown.get(kid, 0)) >= COOLDOWN_SECONDS:
                        self._cooldown[kid] = now
                        self.audio_engine.play_key(key_cfg)
                        self.motion_triggered.emit(kid, key_cfg.name)

                time.sleep(1 / STREAM_FPS)

            except Exception as e:
                print(f"MotionDetector error: {e}")
                time.sleep(0.1)

    def stop(self):
        self.running = False
        self.wait()


import collections

# ── Video Display & Interactive Canvas ────────────────────────────────────────
class VideoWidget(QWidget):
    key_drawn = pyqtSignal(list)   # [x1, y1, x2, y2]

    def __init__(self, config_mgr, parent=None):
        super().__init__(parent)
        self.config_mgr = config_mgr
        self.mode = "zones"

        self._pixmap = None
        self._drawing = False
        self._drag_start = QPoint()
        self._drag_current = QPoint()
        self.glow_map: dict = {}

        self.setMinimumSize(640, 360)
        self.setMouseTracking(True)

    def set_mode(self, mode: str):
        self.mode = mode
        self.setCursor(Qt.CursorShape.CrossCursor if mode == "zones" else Qt.CursorShape.ArrowCursor)
        self.update()

    def update_frame(self, frame: np.ndarray):
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        q_img = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888).copy()
        self._pixmap = QPixmap.fromImage(q_img)
        self.update()

    def trigger_glow(self, key_id: str):
        self.glow_map[key_id] = time.time()
        self.update()

    def _get_draw_target_rect(self) -> QRect:
        if not self._pixmap or self._pixmap.isNull():
            return self.rect()
        pix_size = self._pixmap.size()
        scaled = pix_size.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        ox = (self.width() - scaled.width()) // 2
        oy = (self.height() - scaled.height()) // 2
        return QRect(ox, oy, scaled.width(), scaled.height())

    def _widget_to_native(self, pt: QPoint) -> tuple:
        """Scales widget click point accurately to NATIVE_W x NATIVE_H coordinates."""
        tr = self._get_draw_target_rect()
        rel_x = pt.x() - tr.x()
        rel_y = pt.y() - tr.y()
        nx = max(0, min(NATIVE_W, int(rel_x / max(1, tr.width()) * NATIVE_W)))
        ny = max(0, min(NATIVE_H, int(rel_y / max(1, tr.height()) * NATIVE_H)))
        return nx, ny

    def mousePressEvent(self, event):
        if self.mode != "play" and event.button() == Qt.MouseButton.RightButton:
            pt = event.pos()
            nx, ny = self._widget_to_native(pt)
            for key_cfg in reversed(self.config_mgr.keys):
                x1, y1, x2, y2 = key_cfg.rect
                if x1 <= nx <= x2 and y1 <= ny <= y2:
                    self.config_mgr.keys.remove(key_cfg)
                    self.config_mgr.save()
                    self.update()
                    print(f"🗑 Deleted Key '{key_cfg.name}'")
                    return

        elif self.mode == "zones" and event.button() == Qt.MouseButton.LeftButton:
            self._drawing = True
            self._drag_start = event.pos()
            self._drag_current = event.pos()
            self.update()

    def mouseMoveEvent(self, event):
        if self._drawing:
            self._drag_current = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if self._drawing and event.button() == Qt.MouseButton.LeftButton:
            self._drawing = False
            p1 = self._drag_start
            p2 = event.pos()
            x1_n, y1_n = self._widget_to_native(p1)
            x2_n, y2_n = self._widget_to_native(p2)

            rx1, rx2 = sorted([x1_n, x2_n])
            ry1, ry2 = sorted([y1_n, y2_n])

            if (rx2 - rx1) > 20 and (ry2 - ry1) > 20:
                self.key_drawn.emit([rx1, ry1, rx2, ry2])

            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        tr = self._get_draw_target_rect()

        if self._pixmap and not self._pixmap.isNull():
            painter.drawPixmap(tr, self._pixmap)
        else:
            painter.fillRect(self.rect(), QColor(13, 15, 18))
            painter.setPen(QColor(138, 150, 163))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Camera Feed Loading...")

        now = time.time()

        # Expire old glows
        expired = [kid for kid, t in self.glow_map.items() if (now - t) > 0.8]
        for kid in expired:
            self.glow_map.pop(kid, None)

        # Draw key zones
        for idx, key_cfg in enumerate(self.config_mgr.keys):
            x1, y1, x2, y2 = key_cfg.rect
            wx = tr.x() + int(x1 / NATIVE_W * tr.width())
            wy = tr.y() + int(y1 / NATIVE_H * tr.height())
            ww = int((x2 - x1) / NATIVE_W * tr.width())
            wh = int((y2 - y1) / NATIVE_H * tr.height())
            rect = QRect(wx, wy, ww, wh)

            color = ZONE_COLORS[idx % len(ZONE_COLORS)]
            glow_t = self.glow_map.get(key_cfg.id)

            if self.mode == "play" and glow_t:
                elapsed = now - glow_t
                fade = max(0.0, 1.0 - elapsed / 0.65)
                blink_hi = (math.sin(elapsed * 26) > 0.1) and (fade > 0)

                if blink_hi:
                    painter.fillRect(rect, QColor(255, 255, 255, 160))
                    pen = QPen(QColor(255, 255, 255), 4)
                    painter.setPen(pen)
                    painter.drawRect(rect)
                else:
                    painter.fillRect(rect, QColor(color.red(), color.green(), color.blue(), int(40 + fade * 120)))
                    pen = QPen(color, 3)
                    painter.setPen(pen)
                    painter.drawRect(rect)
            else:
                painter.fillRect(rect, QColor(color.red(), color.green(), color.blue(), 35))
                pen = QPen(color, 2)
                painter.setPen(pen)
                painter.drawRect(rect)

            # Label text
            label = key_cfg.name
            if key_cfg.sound_type == "mp3":
                label += f" [MP3: {Path(key_cfg.file_path).name if key_cfg.file_path else 'None'}]"
            else:
                label += f" [{key_cfg.note}]"

            painter.setPen(QColor(255, 255, 255))
            font = QFont("Segoe UI", 10)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(rect.adjusted(6, 6, -6, -6), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, label)

        # Drag rectangle
        if self._drawing and self.mode == "zones":
            p1, p2 = self._drag_start, self._drag_current
            drag_rect = QRect(min(p1.x(), p2.x()), min(p1.y(), p2.y()), abs(p2.x() - p1.x()), abs(p2.y() - p1.y()))
            painter.fillRect(drag_rect, QColor(0, 229, 160, 25))
            pen = QPen(QColor(0, 229, 160), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(drag_rect)

        painter.end()


# ── Key Config Widget (MP3 Section & Tone Config) ─────────────────────────────
class KeyConfigWidget(QWidget):
    changed = pyqtSignal()
    delete_requested = pyqtSignal(str)

    def __init__(self, key_cfg: KeyConfig, audio_engine: AudioEngine, parent=None):
        super().__init__(parent)
        self.key_cfg = key_cfg
        self.audio_engine = audio_engine
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
            }
            QLabel { font-size: 11px; color: #8a96a3; font-weight: bold; }
        """)

        # 1. Header: Key Name & Delete
        head_layout = QHBoxLayout()
        self.name_edit = QLineEdit(self.key_cfg.name)
        self.name_edit.setPlaceholderText("Section / Key Name")
        self.name_edit.editingFinished.connect(self._on_name_changed)

        del_btn = QPushButton("✕")
        del_btn.setStyleSheet("background: rgba(255,64,96,0.2); color: #ff4060; border: 1px solid rgba(255,64,96,0.4); border-radius: 4px; font-weight: bold; padding: 2px 8px;")
        del_btn.clicked.connect(lambda: self.delete_requested.emit(self.key_cfg.id))

        head_layout.addWidget(self.name_edit, stretch=1)
        head_layout.addWidget(del_btn)

        # 2. Sound Type Selection (Synth Tone vs MP3 File)
        type_layout = QHBoxLayout()
        self.radio_tone = QRadioButton("🎹 Synth Tone")
        self.radio_mp3 = QRadioButton("🎵 MP3 / Song Section")

        if self.key_cfg.sound_type == "mp3":
            self.radio_mp3.setChecked(True)
        else:
            self.radio_tone.setChecked(True)

        self.radio_tone.toggled.connect(self._on_type_changed)
        type_layout.addWidget(self.radio_tone)
        type_layout.addWidget(self.radio_mp3)

        # 3. Tone Selector Panel
        self.tone_panel = QWidget()
        tone_layout = QHBoxLayout(self.tone_panel)
        tone_layout.setContentsMargins(0, 0, 0, 0)

        self.note_combo = QComboBox()
        for note_info in ALL_NOTES:
            self.note_combo.addItem(note_info["label"], note_info["freq"])
        idx = self.note_combo.findText(self.key_cfg.note)
        if idx >= 0:
            self.note_combo.setCurrentIndex(idx)
        self.note_combo.currentIndexChanged.connect(self._on_note_changed)

        tone_layout.addWidget(QLabel("Note:"))
        tone_layout.addWidget(self.note_combo, stretch=1)

        # 4. MP3 Song Section Panel
        self.mp3_panel = QWidget()
        mp3_layout = QVBoxLayout(self.mp3_panel)
        mp3_layout.setContentsMargins(0, 0, 0, 0)
        mp3_layout.setSpacing(4)

        # File picker
        file_layout = QHBoxLayout()
        self.file_path_edit = QLineEdit(self.key_cfg.file_path)
        self.file_path_edit.setPlaceholderText("Select MP3 / WAV file...")
        self.file_path_edit.setReadOnly(True)

        browse_btn = QPushButton("Browse...")
        browse_btn.setStyleSheet("background: rgba(255,255,255,0.1); padding: 4px 8px; border-radius: 4px;")
        browse_btn.clicked.connect(self._browse_mp3)

        file_layout.addWidget(self.file_path_edit, stretch=1)
        file_layout.addWidget(browse_btn)

        # Section Start & Duration
        sec_layout = QHBoxLayout()

        self.start_spin = QDoubleSpinBox()
        self.start_spin.setRange(0.0, 3600.0)
        self.start_spin.setSingleStep(0.5)
        self.start_spin.setSuffix(" s")
        self.start_spin.setValue(self.key_cfg.start_sec)
        self.start_spin.valueChanged.connect(self._on_sec_changed)

        self.dur_spin = QDoubleSpinBox()
        self.dur_spin.setRange(0.1, 60.0)
        self.dur_spin.setSingleStep(0.5)
        self.dur_spin.setSuffix(" s")
        self.dur_spin.setValue(self.key_cfg.duration_sec)
        self.dur_spin.valueChanged.connect(self._on_sec_changed)

        sec_layout.addWidget(QLabel("Start:"))
        sec_layout.addWidget(self.start_spin)
        sec_layout.addWidget(QLabel("Duration:"))
        sec_layout.addWidget(self.dur_spin)

        # Test Preview Button
        preview_btn = QPushButton("🔊 Test Audio Clip")
        preview_btn.setStyleSheet("background: #00e5a0; color: #000; font-weight: bold; padding: 4px 8px; border-radius: 4px;")
        preview_btn.clicked.connect(self._preview_sound)

        mp3_layout.addLayout(file_layout)
        mp3_layout.addLayout(sec_layout)
        mp3_layout.addWidget(preview_btn)

        layout.addLayout(head_layout)
        layout.addLayout(type_layout)
        layout.addWidget(self.tone_panel)
        layout.addWidget(self.mp3_panel)

        self._update_panel_visibility()

    def _update_panel_visibility(self):
        is_mp3 = self.radio_mp3.isChecked()
        self.tone_panel.setVisible(not is_mp3)
        self.mp3_panel.setVisible(is_mp3)

    def _on_name_changed(self):
        self.key_cfg.name = self.name_edit.text()
        self.changed.emit()

    def _on_type_changed(self):
        self.key_cfg.sound_type = "mp3" if self.radio_mp3.isChecked() else "tone"
        self._update_panel_visibility()
        self.changed.emit()

    def _on_note_changed(self):
        label = self.note_combo.currentText()
        freq = self.note_combo.currentData()
        if label and freq:
            self.key_cfg.note = label
            self.key_cfg.freq = float(freq)
            self.changed.emit()

    def _browse_mp3(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Song / MP3 File", "", "Audio Files (*.mp3 *.wav *.ogg)")
        if path:
            self.key_cfg.file_path = path
            self.file_path_edit.setText(path)
            self.changed.emit()

    def _on_sec_changed(self):
        self.key_cfg.start_sec = float(self.start_spin.value())
        self.key_cfg.duration_sec = float(self.dur_spin.value())
        self.changed.emit()

    def _preview_sound(self):
        self.audio_engine.play_key(self.key_cfg)


# ── Main GUI Window ───────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Interactive Deco — Motion Piano & MP3 Song Trigger")
        self.resize(1360, 820)

        self.config_mgr = ConfigManager()
        self.audio_engine = AudioEngine()
        self.camera_stream = CameraStream()
        self.motion_detector = MotionDetector(self.config_mgr, self.audio_engine)

        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Header Navigation Bar
        header = QWidget()
        header.setStyleSheet("background-color: #14171d; border-bottom: 1px solid rgba(255,255,255,0.08); padding: 8px 16px;")
        head_layout = QHBoxLayout(header)

        title_lbl = QLabel("🎹 Interactive Deco")
        title_lbl.setStyleSheet("font-size: 18px; font-weight: bold; color: #ffffff;")
        sub_lbl = QLabel("Motion-Triggered Song Sections & Piano Tones")
        sub_lbl.setStyleSheet("font-size: 11px; color: #8a96a3;")

        brand_box = QVBoxLayout()
        brand_box.addWidget(title_lbl)
        brand_box.addWidget(sub_lbl)

        # Mode Buttons
        mode_box = QHBoxLayout()
        self.btn_zones = QPushButton("🗺 Draw Keys")
        self.btn_config = QPushButton("🎛 Config Tunes & MP3")
        self.btn_play = QPushButton("▶ PLAY Mode")

        for b in [self.btn_zones, self.btn_config, self.btn_play]:
            b.setCheckable(True)
            b.setStyleSheet("""
                QPushButton { background: transparent; border: 1px solid transparent; padding: 6px 14px; font-weight: bold; color: #8a96a3; border-radius: 6px; }
                QPushButton:checked { background: rgba(0,229,160,0.15); border: 1px solid #00e5a0; color: #00e5a0; }
                QPushButton:hover { background: rgba(255,255,255,0.05); }
            """)
            mode_box.addWidget(b)

        self.btn_zones.setChecked(True)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.btn_zones, 0)
        self.mode_group.addButton(self.btn_config, 1)
        self.mode_group.addButton(self.btn_play, 2)
        self.mode_group.idClicked.connect(self._on_mode_changed)

        save_btn = QPushButton("💾 Save Config")
        save_btn.setStyleSheet("background: #00e5a0; color: #000; font-weight: bold; padding: 6px 14px; border-radius: 6px;")
        save_btn.clicked.connect(self.save_config)

        head_layout.addLayout(brand_box)
        head_layout.addStretch()
        head_layout.addLayout(mode_box)
        head_layout.addStretch()
        head_layout.addWidget(save_btn)

        root_layout.addWidget(header)

        # 2. Workspace Body (Video Feed + Side Panel)
        workspace = QWidget()
        ws_layout = QHBoxLayout(workspace)
        ws_layout.setContentsMargins(12, 12, 12, 12)
        ws_layout.setSpacing(12)

        self.video_widget = VideoWidget(self.config_mgr)
        ws_layout.addWidget(self.video_widget, stretch=1)

        # Side Panel Stack
        side_panel = QWidget()
        side_panel.setMinimumWidth(360)
        side_panel.setMaximumWidth(400)
        side_panel.setStyleSheet("background-color: #14171d; border-left: 1px solid rgba(255,255,255,0.08);")

        self.panel_stack = QStackedLayout(side_panel)

        # View 1: Zones Setup
        self.view_zones = QWidget()
        vz_layout = QVBoxLayout(self.view_zones)
        vz_layout.setContentsMargins(14, 14, 14, 14)
        vz_title = QLabel("Draw Keys / Zones")
        vz_title.setStyleSheet("font-size: 16px; font-weight: bold;")
        vz_desc = QLabel("Click and drag rectangles directly on the live camera feed to define interactive keys.")
        vz_desc.setWordWrap(True)

        grid_btn = QPushButton("⚡ Auto 3x4 Grid")
        grid_btn.setStyleSheet("background: rgba(255,255,255,0.08); padding: 8px; font-weight: bold; border-radius: 6px;")
        grid_btn.clicked.connect(self._auto_grid)

        clear_btn = QPushButton("Clear All Keys")
        clear_btn.setStyleSheet("background: rgba(255,64,96,0.15); color: #ff4060; padding: 8px; font-weight: bold; border-radius: 6px;")
        clear_btn.clicked.connect(self._clear_all)

        vz_layout.addWidget(vz_title)
        vz_layout.addWidget(vz_desc)
        vz_layout.addWidget(grid_btn)
        vz_layout.addWidget(clear_btn)
        vz_layout.addStretch()

        # View 2: Config Tunes & MP3
        self.view_config = QWidget()
        vc_layout = QVBoxLayout(self.view_config)
        vc_layout.setContentsMargins(14, 14, 14, 14)
        vc_title = QLabel("Configure Tunes & MP3s")
        vc_title.setStyleSheet("font-size: 16px; font-weight: bold;")

        self.config_scroll = QScrollArea()
        self.config_scroll.setWidgetResizable(True)
        self.config_scroll.setStyleSheet("border: none; background: transparent;")

        self.config_container = QWidget()
        self.config_list_layout = QVBoxLayout(self.config_container)
        self.config_list_layout.setContentsMargins(0, 0, 0, 0)
        self.config_list_layout.setSpacing(8)
        self.config_list_layout.addStretch()
        self.config_scroll.setWidget(self.config_container)

        vc_layout.addWidget(vc_title)
        vc_layout.addWidget(self.config_scroll)

        # View 3: Play Mode
        self.view_play = QWidget()
        vp_layout = QVBoxLayout(self.view_play)
        vp_layout.setContentsMargins(14, 14, 14, 14)
        vp_title = QLabel("PLAY Mode Active")
        vp_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #00e5a0;")
        vp_desc = QLabel("Move your hand in front of the camera. Motion over keys triggers synth tones or MP3 song sections!")
        vp_desc.setWordWrap(True)

        log_lbl = QLabel("📋 Motion Trigger Log:")
        log_lbl.setStyleSheet("font-weight: bold; color: #8a96a3;")

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setStyleSheet("background-color: rgba(0,0,0,0.4); border: 1px solid rgba(255,255,255,0.08); font-family: monospace; font-size: 11px; color: #00e5a0;")

        vp_layout.addWidget(vp_title)
        vp_layout.addWidget(vp_desc)
        vp_layout.addWidget(log_lbl)
        vp_layout.addWidget(self.log_box)

        self.panel_stack.addWidget(self.view_zones)
        self.panel_stack.addWidget(self.view_config)
        self.panel_stack.addWidget(self.view_play)

        ws_layout.addWidget(side_panel)
        root_layout.addWidget(workspace, stretch=1)

        # 3. Status bar
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("background-color: #0a0b0e; color: #8a96a3; font-size: 12px;")
        self.setStatusBar(self.status_bar)
        self._update_status("Ready")

        self.refresh_config_panel()

    def _connect_signals(self):
        self.camera_stream.frame_ready.connect(self.video_widget.update_frame)
        self.camera_stream.frame_ready.connect(self.motion_detector.update_frame)
        self.motion_detector.motion_triggered.connect(self._on_motion_triggered)
        self.video_widget.key_drawn.connect(self._on_key_drawn)

    def _on_key_drawn(self, rect: list):
        idx = len(self.config_mgr.keys) + 1
        note_info = ALL_NOTES[(idx - 1) % len(ALL_NOTES)]
        key_cfg = KeyConfig(
            id=f"k_{int(time.time() * 1000) % 1000000}",
            name=f"Key {idx}",
            rect=rect,
            sound_type="tone",
            note=note_info["label"],
            freq=note_info["freq"]
        )
        self.config_mgr.keys.append(key_cfg)
        self.save_config()
        self.refresh_config_panel()
        self._update_status(f"Added {key_cfg.name}")

    def _on_motion_triggered(self, key_id: str, name: str):
        self.video_widget.trigger_glow(key_id)
        msg = f"🎵 Motion Triggered: '{name}'"
        self._update_status(msg)
        t_str = time.strftime("%H:%M:%S")
        self.log_box.append(f"[{t_str}] {msg}")

    def _on_mode_changed(self, mode_idx: int):
        mode_names = ["zones", "config", "play"]
        mode = mode_names[mode_idx]

        self.panel_stack.setCurrentIndex(mode_idx)
        self.video_widget.set_mode(mode)
        self.motion_detector.set_enabled(mode == "play")

        if mode == "play":
            self.save_config()
            self._update_status("PLAY Mode Active — Camera Motion Detector Running")
        else:
            self._update_status(f"Switched to {mode.upper()} mode")

    def refresh_config_panel(self):
        while self.config_list_layout.count() > 1:
            child = self.config_list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for key_cfg in self.config_mgr.keys:
            item = KeyConfigWidget(key_cfg, self.audio_engine)
            item.changed.connect(self.save_config)
            item.delete_requested.connect(self._on_delete_key)
            self.config_list_layout.insertWidget(self.config_list_layout.count() - 1, item)

    def _on_delete_key(self, key_id: str):
        self.config_mgr.keys = [k for k in self.config_mgr.keys if k.id != key_id]
        self.save_config()
        self.refresh_config_panel()
        self.video_widget.update()
        self._update_status("Deleted key")

    def _auto_grid(self):
        self.config_mgr.auto_grid_3x4()
        self.refresh_config_panel()
        self.video_widget.update()
        self._update_status("Generated 3x4 layout")

    def _clear_all(self):
        self.config_mgr.keys.clear()
        self.save_config()
        self.refresh_config_panel()
        self.video_widget.update()
        self._update_status("Cleared all keys")

    def save_config(self):
        self.config_mgr.save()
        self.video_widget.update()
        self._update_status("Configuration Saved ✔")

    def _update_status(self, msg: str):
        nk = len(self.config_mgr.keys)
        self.status_bar.showMessage(f"Keys: {nk}  |  {msg}")


# ── Application Main Entry Point ──────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setStyleSheet("""
        QMainWindow, QWidget { background-color: #0d0f12; color: #e0e6ed; font-family: 'Segoe UI', sans-serif; }
    """)

    window = MainWindow()
    window.show()

    window.camera_stream.start()
    window.motion_detector.start()

    ret = app.exec()

    window.motion_detector.stop()
    window.camera_stream.stop()
    sys.exit(ret)


if __name__ == "__main__":
    main()
