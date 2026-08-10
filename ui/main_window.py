"""
ui/main_window.py — Main Application Window with navbar, stacked side panels, video stream, and status bar
"""

import time
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QStackedLayout, QStatusBar, QVBoxLayout, QWidget
)

from config import Zone
from constants import APP_NAME, APP_SUBTITLE
from ui.tile_panel import TilePanel
from ui.video_widget import VideoWidget
from ui.zone_panel import ZonePanel


class MainWindow(QMainWindow):

    def __init__(self, config_mgr, camera_stream, motion_detector, audio_engine):
        super().__init__()
        self.config_mgr = config_mgr
        self.camera_stream = camera_stream
        self.motion_detector = motion_detector
        self.audio_engine = audio_engine

        self.setWindowTitle(f"{APP_NAME} — Native Desktop App")
        self.resize(1340, 800)

        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── 1. Navbar Header ──────────────────────────────────────────────────
        header = QWidget()
        header.setObjectName("headerBar")
        head_layout = QHBoxLayout(header)
        head_layout.setContentsMargins(16, 8, 16, 8)

        # Brand
        brand_layout = QVBoxLayout()
        title_lbl = QLabel(f"🎹  {APP_NAME}")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        sub_lbl = QLabel(APP_SUBTITLE)
        sub_lbl.setStyleSheet("font-size: 11px; color: #8a96a3;")
        brand_layout.addWidget(title_lbl)
        brand_layout.addWidget(sub_lbl)

        # Mode Tabs (Zones, Tiles, Play)
        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(6)
        self.btn_zones = QPushButton("🗺 Zones")
        self.btn_tiles = QPushButton("🎛 Tiles")
        self.btn_play = QPushButton("▶ Play")

        for b in [self.btn_zones, self.btn_tiles, self.btn_play]:
            b.setCheckable(True)
            b.setProperty("class", "modeBtn")
            mode_layout.addWidget(b)

        self.btn_zones.setChecked(True)

        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.btn_zones, 0)
        self.mode_group.addButton(self.btn_tiles, 1)
        self.mode_group.addButton(self.btn_play, 2)
        self.mode_group.idClicked.connect(self._on_mode_changed)

        # Camera dropdown & Audio status
        right_layout = QHBoxLayout()
        right_layout.setSpacing(10)

        self.audio_lbl = QLabel("🔊 Pygame Audio" if self.audio_engine.active else "🔇 Audio Error")
        audio_color = "#00e5a0" if self.audio_engine.active else "#ff4060"
        self.audio_lbl.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {audio_color}; padding: 4px 10px; background: rgba(0,0,0,0.3); border-radius: 12px;")

        self.cam_combo = QComboBox()
        self.refresh_cameras()
        self.cam_combo.currentIndexChanged.connect(self._on_camera_changed)

        test_audio_btn = QPushButton("🧪 Test Audio")
        test_audio_btn.setProperty("class", "actionBtn")
        test_audio_btn.clicked.connect(self.test_audio)

        test_trig_btn = QPushButton("⚡ Test Trigger")
        test_trig_btn.setProperty("class", "actionBtn")
        test_trig_btn.clicked.connect(self.test_trigger)

        save_btn = QPushButton("💾 Save All")
        save_btn.setProperty("class", "actionBtn accentBtn")
        save_btn.clicked.connect(self.save_all)

        right_layout.addWidget(self.audio_lbl)
        right_layout.addWidget(self.cam_combo)
        right_layout.addWidget(test_audio_btn)
        right_layout.addWidget(test_trig_btn)
        right_layout.addWidget(save_btn)

        head_layout.addLayout(brand_layout)
        head_layout.addStretch()
        head_layout.addLayout(mode_layout)
        head_layout.addStretch()
        head_layout.addLayout(right_layout)

        root_layout.addWidget(header)

        # ── 2. Workspace Body (Video Feed + Side Panel) ───────────────────────
        workspace = QWidget()
        ws_layout = QHBoxLayout(workspace)
        ws_layout.setContentsMargins(12, 12, 12, 12)
        ws_layout.setSpacing(12)

        # Live Video Widget
        self.video_widget = VideoWidget(self.config_mgr)
        ws_layout.addWidget(self.video_widget, stretch=1)

        # Side Panel (Stacked: Zones, Tiles, Play Views)
        side_panel = QWidget()
        side_panel.setObjectName("sidePanel")
        self.panel_stack = QStackedLayout(side_panel)

        self.zone_panel = ZonePanel(self.config_mgr)
        self.tile_panel = TilePanel(self.config_mgr)

        # Play Status Panel with Debug Log
        self.play_panel = QWidget()
        play_layout = QVBoxLayout(self.play_panel)
        play_layout.setContentsMargins(16, 16, 16, 16)
        play_layout.setSpacing(10)

        play_title = QLabel("Play Mode Active")
        play_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #00e5a0;")
        play_desc = QLabel("Wave your hand in front of the camera zones to play real-time musical notes.")
        play_desc.setWordWrap(True)
        play_desc.setStyleSheet("color: #8a96a3; font-size: 13px;")

        self.play_stats_lbl = QLabel()
        self.play_stats_lbl.setStyleSheet("font-size: 13px; font-weight: 600; padding: 10px; background: rgba(255,255,255,0.03); border-radius: 8px;")

        # Debug Trigger Button inside Play Panel
        play_test_btn = QPushButton("⚡ Simulate Motion Trigger")
        play_test_btn.setProperty("class", "actionBtn accentBtn")
        play_test_btn.clicked.connect(self.test_trigger)

        # Debug Log Output Box
        log_title = QLabel("📋 Debug Event Log")
        log_title.setStyleSheet("font-size: 13px; font-weight: bold; color: #8a96a3;")

        from PyQt6.QtWidgets import QTextEdit
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setStyleSheet("background-color: rgba(0,0,0,0.4); border: 1px solid rgba(255,255,255,0.08); font-family: 'Consolas', monospace; font-size: 11px; color: #00e5a0;")

        play_layout.addWidget(play_title)
        play_layout.addWidget(play_desc)
        play_layout.addWidget(self.play_stats_lbl)
        play_layout.addWidget(play_test_btn)
        play_layout.addWidget(log_title)
        play_layout.addWidget(self.log_box)

        self.panel_stack.addWidget(self.zone_panel)
        self.panel_stack.addWidget(self.tile_panel)
        self.panel_stack.addWidget(self.play_panel)

        ws_layout.addWidget(side_panel)
        root_layout.addWidget(workspace, stretch=1)

        # ── 3. Status Bar ─────────────────────────────────────────────────────
        self.status_bar = QStatusBar()
        self.status_bar.setObjectName("statusBar")
        self.setStatusBar(self.status_bar)
        self.update_status_bar("Ready")

    def refresh_cameras(self):
        self.cam_combo.blockSignals(True)
        self.cam_combo.clear()
        cams = self.camera_stream.list_cameras()
        for c in cams:
            self.cam_combo.addItem(c["name"], c["index"])
        self.cam_combo.blockSignals(False)

    def _connect_signals(self):
        # Camera thread emitting frames -> Video widget & Motion detector
        self.camera_stream.frame_ready.connect(self.video_widget.update_frame)
        self.camera_stream.frame_ready.connect(self.motion_detector.update_frame)

        # Motion detector emitting triggers -> Audio engine & Video widget glow
        self.motion_detector.motion_triggered.connect(self._on_motion_triggered)

        # Video widget drawing events -> Zone config
        self.video_widget.zone_created.connect(self._on_zone_created)

        # Panel updates -> UI refresh
        self.zone_panel.zones_updated.connect(self._on_config_updated)
        self.tile_panel.tiles_updated.connect(self._on_config_updated)

    def _on_zone_created(self, rect: list):
        idx = len(self.config_mgr.presets) + 1
        zone = Zone(
            id=f"z_{int(time.time() * 1000) % 1000000}",
            name=f"Zone {idx}",
            rect=rect
        )
        self.config_mgr.presets.append(zone)
        self.config_mgr.save_presets()
        self.zone_panel.refresh_list()
        self._on_config_updated()
        self.update_status_bar(f"Created {zone.name}")

    def _on_motion_triggered(self, tile_id: int, note: str, freq: float, intensity: float):
        # 1. Play Pygame sound in-process
        self.audio_engine.play(freq)
        # 2. Trigger native vector glow animation on video widget
        self.video_widget.trigger_glow(tile_id, intensity)
        msg = f"🎵 Triggered Tile #{tile_id + 1} ({note} - {freq:.1f}Hz)"
        self.update_status_bar(msg)
        if hasattr(self, "log_box"):
            t_str = time.strftime("%H:%M:%S")
            self.log_box.append(f"[{t_str}] {msg}")

    def test_audio(self):
        """Plays a test C major arpeggio scale to test Pygame audio engine."""
        import threading
        def _seq():
            test_freqs = [261.63, 329.63, 392.00, 523.25]
            for f in test_freqs:
                self.audio_engine.play(f)
                time.sleep(0.2)
        threading.Thread(target=_seq, daemon=True).start()
        self.update_status_bar("🧪 Playing test audio scale (C4-E4-G4-C5)")
        if hasattr(self, "log_box"):
            t_str = time.strftime("%H:%M:%S")
            self.log_box.append(f"[{t_str}] 🧪 Test audio scale triggered")

    def test_trigger(self):
        """Simulates a motion trigger event on the first configured tile."""
        if not self.config_mgr.tiles:
            self.update_status_bar("⚠ No tiles configured. Click '⚡ 3x4 Grid' or '+ Tile' first!")
            return
        tile = self.config_mgr.tiles[0]
        self._on_motion_triggered(tile.tile_id, tile.note, tile.freq, 0.8)

    def _on_mode_changed(self, mode_idx: int):
        mode_names = ["zones", "tiles", "play"]
        mode = mode_names[mode_idx]

        self.panel_stack.setCurrentIndex(mode_idx)
        self.video_widget.set_mode(mode)

        # Enable/Disable motion detection
        is_play = (mode == "play")
        self.motion_detector.set_enabled(is_play)

        if is_play:
            # Auto-save configuration before play mode
            self.config_mgr.save_all()
            self.play_stats_lbl.setText(
                f"Active Tiles: {len(self.config_mgr.tiles)}\n"
                f"Active Zones: {len(self.config_mgr.presets)}"
            )
            self.update_status_bar("PLAY mode active — Motion detection running")
        else:
            self.update_status_bar(f"Mode switched to {mode.upper()}")

    def _on_camera_changed(self, idx):
        cam_idx = self.cam_combo.currentData()
        if cam_idx is not None:
            self.camera_stream.switch_camera(cam_idx)
            self.update_status_bar(f"Switched to Camera {cam_idx}")

    def _on_config_updated(self):
        self.tile_panel.refresh_list()
        self.video_widget.update()

    def save_all(self):
        self.config_mgr.save_all()
        self.update_status_bar("Configuration saved successfully ✔")

    def update_status_bar(self, msg: str):
        nz = len(self.config_mgr.presets)
        nt = len(self.config_mgr.tiles)
        self.status_bar.showMessage(f"Mode: {self.video_widget.mode.upper()}  |  {nz} Zones  |  {nt} Tiles  |  {msg}")
