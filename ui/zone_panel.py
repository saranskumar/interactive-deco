"""
ui/zone_panel.py — Side panel for managing areas/zones
"""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QVBoxLayout, QWidget
)

from config import Zone


class ZoneItemWidget(QWidget):

    name_changed = pyqtSignal(str, str)
    delete_requested = pyqtSignal(str)

    def __init__(self, zone: Zone, parent=None):
        super().__init__(parent)
        self.zone = zone

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)

        self.name_edit = QLineEdit(zone.name)
        self.name_edit.editingFinished.connect(
            lambda: self.name_changed.emit(self.zone.id, self.name_edit.text())
        )

        rect_txt = f"[{zone.rect[0]}, {zone.rect[1]}, {zone.rect[2]}, {zone.rect[3]}]"
        self.rect_label = QLabel(rect_txt)
        self.rect_label.setStyleSheet("color: #8a96a3; font-size: 11px;")

        del_btn = QPushButton("✕")
        del_btn.setProperty("class", "dangerBtn")
        del_btn.setFixedWidth(28)
        del_btn.clicked.connect(lambda: self.delete_requested.emit(self.zone.id))

        layout.addWidget(self.name_edit)
        layout.addWidget(self.rect_label)
        layout.addWidget(del_btn)


class ZonePanel(QWidget):

    zones_updated = pyqtSignal()

    def __init__(self, config_mgr, parent=None):
        super().__init__(parent)
        self.config_mgr = config_mgr
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # Header & Clear Button
        head_layout = QHBoxLayout()
        title = QLabel("Area Zones")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")

        clear_btn = QPushButton("Clear All")
        clear_btn.setProperty("class", "dangerBtn")
        clear_btn.clicked.connect(self.clear_all_zones)

        head_layout.addWidget(title)
        head_layout.addStretch()
        head_layout.addWidget(clear_btn)

        desc = QLabel("Click and drag rectangles directly on the camera feed to define interactive piano zones.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #8a96a3; font-size: 12px;")

        # Scrollable zone list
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
        # Clear items
        while self.list_layout.count() > 1:
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for zone in self.config_mgr.presets:
            item = ZoneItemWidget(zone)
            item.name_changed.connect(self.on_rename_zone)
            item.delete_requested.connect(self.on_delete_zone)
            self.list_layout.insertWidget(self.list_layout.count() - 1, item)

    def on_rename_zone(self, zone_id: str, new_name: str):
        for z in self.config_mgr.presets:
            if z.id == zone_id:
                z.name = new_name
                break
        self.config_mgr.save_presets()
        self.zones_updated.emit()

    def on_delete_zone(self, zone_id: str):
        self.config_mgr.presets = [z for z in self.config_mgr.presets if z.id != zone_id]
        self.config_mgr.tiles = [t for t in self.config_mgr.tiles if t.area_id != zone_id]
        self.config_mgr.save_all()
        self.refresh_list()
        self.zones_updated.emit()

    def clear_all_zones(self):
        self.config_mgr.presets.clear()
        self.config_mgr.tiles.clear()
        self.config_mgr.save_all()
        self.refresh_list()
        self.zones_updated.emit()
