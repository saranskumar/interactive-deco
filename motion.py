"""
motion.py — Motion Detector running in a dedicated QThread
"""

import collections
import time
import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from constants import (
    BLUR_KERNEL, COOLDOWN_SECONDS, DIFF_THRESHOLD,
    MOTION_THRESHOLD, SMOOTHING_WINDOW, STREAM_FPS
)


class MotionDetector(QThread):

    motion_triggered = pyqtSignal(int, str, float, float)

    def __init__(self, config_mgr):
        super().__init__()
        self.config_mgr = config_mgr
        self.enabled = False
        self.running = False

        self._latest_frame = None
        self._prev_gray = None
        self._history: dict = {}
        self._cooldown: dict = {}

    def update_frame(self, frame: np.ndarray):
        """Called whenever CameraStream emits a new frame."""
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
                areas_map = {z.id: z for z in self.config_mgr.presets}
                now = time.time()

                for tile in self.config_mgr.tiles:
                    tid = tile.tile_id
                    area = areas_map.get(tile.area_id)
                    if not area:
                        continue

                    x1, y1, x2, y2 = area.rect
                    x1c = int(max(0, x1))
                    x2c = int(min(fw, x2))
                    y1c = int(max(0, y1))
                    y2c = int(min(fh, y2))
                    if x2c <= x1c or y2c <= y1c:
                        continue

                    motion_px = int(mask[y1c:y2c, x1c:x2c].sum() / 255)
                    hist = self._history.setdefault(
                        tid, collections.deque(maxlen=SMOOTHING_WINDOW)
                    )
                    hist.append(motion_px)
                    smooth = int(sum(hist) / len(hist))

                    # Adaptive size threshold
                    area_size = (x2c - x1c) * (y2c - y1c)
                    thresh = min(MOTION_THRESHOLD, max(200, int(area_size * 0.06)))

                    if smooth > thresh and (now - self._cooldown.get(tid, 0)) >= COOLDOWN_SECONDS:
                        self._cooldown[tid] = now
                        intensity = min(1.0, smooth / (thresh * 2.5))
                        self.motion_triggered.emit(tid, tile.note, tile.freq, intensity)

                time.sleep(1 / STREAM_FPS)

            except Exception as e:
                print(f"MotionDetector error: {e}")
                time.sleep(0.1)

    def stop(self):
        self.running = False
        self.wait()
