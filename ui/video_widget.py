"""
ui/video_widget.py — Video Widget handling native QPainter overlay and zone drawing
"""

import math
import time
import cv2
import numpy as np
from PyQt6.QtCore import QPoint, QRect, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QImage, QPainter, QPen, QPixmap
)
from PyQt6.QtWidgets import QWidget

from constants import NATIVE_H, NATIVE_W, ZONE_COLORS


class VideoWidget(QWidget):

    zone_created = pyqtSignal(list)   # [x1, y1, x2, y2] in NATIVE_W x NATIVE_H coords

    def __init__(self, config_mgr, parent=None):
        super().__init__(parent)
        self.config_mgr = config_mgr
        self.mode = "zones"

        self._current_frame = None
        self._pixmap = None

        # Drag state
        self._drawing = False
        self._drag_start = QPoint()
        self._drag_current = QPoint()

        # Glow state for play mode: tile_id -> {t, intensity}
        self.glow_map: dict = {}

        self.setMinimumSize(640, 360)
        self.setMouseTracking(True)

    def set_mode(self, mode: str):
        self.mode = mode
        self.setCursor(Qt.CursorShape.CrossCursor if mode == "zones" else Qt.CursorShape.ArrowCursor)
        self.update()

    def update_frame(self, frame: np.ndarray):
        """Converts BGR numpy array to QPixmap safely."""
        self._current_frame = frame
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        q_img = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888).copy()
        self._pixmap = QPixmap.fromImage(q_img)
        self.update()

    def trigger_glow(self, tile_id: int, intensity: float):
        self.glow_map[tile_id] = {"t": time.time(), "intensity": intensity}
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

    # ── Mouse Interaction ──────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if self.mode == "zones" and event.button() == Qt.MouseButton.LeftButton:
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
                self.zone_created.emit([rx1, ry1, rx2, ry2])

            self.update()

    # ── QPainter Painting ─────────────────────────────────────────────────────
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        tr = self._get_draw_target_rect()

        # 1. Paint live camera frame perfectly centered
        if self._pixmap and not self._pixmap.isNull():
            painter.drawPixmap(tr, self._pixmap)
        else:
            painter.fillRect(self.rect(), QColor(13, 15, 18))
            painter.setPen(QColor(138, 150, 163))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Waiting for camera stream...")

        now = time.time()
        tiles_by_area = {t.area_id: t for t in self.config_mgr.tiles}

        # Expire old glows
        expired = [tid for tid, g in self.glow_map.items() if (now - g["t"]) > 0.8]
        for tid in expired:
            self.glow_map.pop(tid, None)

        # 2. Paint Zone overlays
        for idx, zone in enumerate(self.config_mgr.presets):
            x1, y1, x2, y2 = zone.rect
            wx = tr.x() + int(x1 / NATIVE_W * tr.width())
            wy = tr.y() + int(y1 / NATIVE_H * tr.height())
            ww = int((x2 - x1) / NATIVE_W * tr.width())
            wh = int((y2 - y1) / NATIVE_H * tr.height())
            rect = QRect(wx, wy, ww, wh)

            color = ZONE_COLORS[idx % len(ZONE_COLORS)]
            tile = tiles_by_area.get(zone.id)

            if self.mode == "play" and tile:
                glow = self.glow_map.get(tile.tile_id)
                if glow:
                    elapsed = now - glow["t"]
                    fade = max(0.0, 1.0 - elapsed / 0.65)
                    blink_hi = (math.sin(elapsed * 26) > 0.1) and (fade > 0)

                    if blink_hi:
                        painter.fillRect(rect, QColor(255, 255, 255, 160))
                        pen = QPen(QColor(255, 255, 255), 4)
                        painter.setPen(pen)
                        painter.drawRect(rect)
                    else:
                        fill_alpha = int(30 + fade * 120 * glow.get("intensity", 0.7))
                        painter.fillRect(rect, QColor(color.red(), color.green(), color.blue(), fill_alpha))
                        pen = QPen(color, 3)
                        painter.setPen(pen)
                        painter.drawRect(rect)
                else:
                    painter.fillRect(rect, QColor(color.red(), color.green(), color.blue(), 15))
                    pen = QPen(color, 1, Qt.PenStyle.DashLine)
                    painter.setPen(pen)
                    painter.drawRect(rect)

                painter.setPen(QColor(255, 255, 255))
                font_bold = QFont("Segoe UI", 12)
                font_bold.setBold(True)
                painter.setFont(font_bold)
                painter.drawText(rect.adjusted(8, 8, -8, -8), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, tile.note)

            else:
                painter.fillRect(rect, QColor(color.red(), color.green(), color.blue(), 40))
                pen = QPen(color, 2)
                painter.setPen(pen)
                painter.drawRect(rect)

                label = zone.name
                if self.mode == "tiles" and tile:
                    label = f"{tile.note} - {zone.name}"

                painter.setPen(QColor(255, 255, 255))
                font_demi = QFont("Segoe UI", 10)
                font_demi.setBold(True)
                painter.setFont(font_demi)
                painter.drawText(rect.adjusted(6, 6, -6, -6), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, label)

        # 3. Paint active drag rectangle in zones mode
        if self._drawing and self.mode == "zones":
            p1 = self._drag_start
            p2 = self._drag_current
            drag_rect = QRect(
                min(p1.x(), p2.x()), min(p1.y(), p2.y()),
                abs(p2.x() - p1.x()), abs(p2.y() - p1.y())
            )
            painter.fillRect(drag_rect, QColor(0, 229, 160, 25))
            pen = QPen(QColor(0, 229, 160), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(drag_rect)

        painter.end()
