"""
ui/tile_panel.py — Side panel for configuring tiles and mapping notes to zones
"""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget
)

from config import Tile
from constants import ALL_NOTES


class TileItemWidget(QWidget):

    changed = pyqtSignal()
    delete_requested = pyqtSignal(int)

    def __init__(self, tile: Tile, config_mgr, parent=None):
        super().__init__(parent)
        self.tile = tile
        self.config_mgr = config_mgr

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
            }
        """)

        # Top row: Tile Number & Delete Button
        top_layout = QHBoxLayout()
        num_lbl = QLabel(f"TILE #{tile.tile_id + 1}")
        num_lbl.setStyleSheet("font-weight: bold; color: #00e5a0; font-size: 11px;")

        del_btn = QPushButton("✕")
        del_btn.setProperty("class", "dangerBtn")
        del_btn.setFixedWidth(24)
        del_btn.setFixedHeight(22)
        del_btn.clicked.connect(lambda: self.delete_requested.emit(self.tile.tile_id))

        top_layout.addWidget(num_lbl)
        top_layout.addStretch()
        top_layout.addWidget(del_btn)

        # Selectors: Zone and Note
        sel_layout = QHBoxLayout()

        self.area_combo = QComboBox()
        self.refresh_areas()
        self.area_combo.currentIndexChanged.connect(self._on_area_changed)

        self.note_combo = QComboBox()
        for note in ALL_NOTES:
            self.note_combo.addItem(note["label"], note["freq"])

        # Set current note selection
        idx = self.note_combo.findText(tile.note)
        if idx >= 0:
            self.note_combo.setCurrentIndex(idx)
        self.note_combo.currentIndexChanged.connect(self._on_note_changed)

        sel_layout.addWidget(self.area_combo, stretch=1)
        sel_layout.addWidget(self.note_combo, stretch=1)

        layout.addLayout(top_layout)
        layout.addLayout(sel_layout)

    def refresh_areas(self):
        self.area_combo.blockSignals(True)
        self.area_combo.clear()
        for zone in self.config_mgr.presets:
            self.area_combo.addItem(zone.name, zone.id)

        idx = self.area_combo.findData(self.tile.area_id)
        if idx >= 0:
            self.area_combo.setCurrentIndex(idx)
        self.area_combo.blockSignals(False)

    def _on_area_changed(self, idx):
        zone_id = self.area_combo.currentData()
        if zone_id:
            self.tile.area_id = zone_id
            z = next((x for x in self.config_mgr.presets if x.id == zone_id), None)
            self.tile.area_name = z.name if z else ""
            self.config_mgr.save_session()
            self.changed.emit()

    def _on_note_changed(self, idx):
        label = self.note_combo.currentText()
        freq = self.note_combo.currentData()
        if label and freq:
            self.tile.note = label
            self.tile.freq = float(freq)
            self.config_mgr.save_session()
            self.changed.emit()


class TilePanel(QWidget):

    tiles_updated = pyqtSignal()

    def __init__(self, config_mgr, parent=None):
        super().__init__(parent)
        self.config_mgr = config_mgr
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # Header
        head_layout = QHBoxLayout()
        title = QLabel("Tile Config")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")

        add_btn = QPushButton("+ Tile")
        add_btn.setProperty("class", "actionBtn accentBtn")
        add_btn.clicked.connect(self.add_tile)

        grid_btn = QPushButton("⚡ 3x4 Grid")
        grid_btn.setProperty("class", "actionBtn")
        grid_btn.clicked.connect(self.auto_grid)

        head_layout.addWidget(title)
        head_layout.addStretch()
        head_layout.addWidget(add_btn)
        head_layout.addWidget(grid_btn)

        desc = QLabel("Assign a zone and a musical note to each tile.")
        desc.setStyleSheet("color: #8a96a3; font-size: 12px;")

        # Scrollable tile list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(6)
        self.list_layout.addStretch()
        self.scroll.setWidget(self.list_container)

        main_layout.addLayout(head_layout)
        main_layout.addWidget(desc)
        main_layout.addWidget(self.scroll)

        self.refresh_list()

    def refresh_list(self):
        while self.list_layout.count() > 1:
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for tile in self.config_mgr.tiles:
            item = TileItemWidget(tile, self.config_mgr)
            item.changed.connect(lambda: self.tiles_updated.emit())
            item.delete_requested.connect(self.on_delete_tile)
            self.list_layout.insertWidget(self.list_layout.count() - 1, item)

    def add_tile(self):
        idx = len(self.config_mgr.tiles)
        preset = (
            self.config_mgr.presets[idx % len(self.config_mgr.presets)]
            if self.config_mgr.presets else None
        )
        note_info = ALL_NOTES[idx % len(ALL_NOTES)]
        tile = Tile(
            tile_id=idx,
            area_id=preset.id if preset else "",
            area_name=preset.name if preset else "",
            note=note_info["label"],
            freq=note_info["freq"],
        )
        self.config_mgr.tiles.append(tile)
        self.config_mgr.save_session()
        self.refresh_list()
        self.tiles_updated.emit()

    def auto_grid(self):
        self.config_mgr.auto_grid_3x4()
        self.refresh_list()
        self.tiles_updated.emit()

    def on_delete_tile(self, tile_id: int):
        self.config_mgr.tiles = [t for t in self.config_mgr.tiles if t.tile_id != tile_id]
        # Re-index remaining tiles
        for idx, t in enumerate(self.config_mgr.tiles):
            t.tile_id = idx
        self.config_mgr.save_session()
        self.refresh_list()
        self.tiles_updated.emit()
