"""
camera.py — Camera capture QThread emitting Qt signals
"""

import time
import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from constants import STREAM_FPS


class CameraStream(QThread):
    frame_ready = pyqtSignal(np.ndarray)
    camera_changed = pyqtSignal(int)
    error_occurred = pyqtSignal(str)

    def __init__(self, camera_idx: int = 0):
        super().__init__()
        self.camera_idx = camera_idx
        self._cap = None
        self.running = False

    def run(self):
        self.running = True
        if not self._auto_find_camera():
            print("⚠ Camera not opened initially — scanning in background...")
        fail_count = 0

        while self.running:
            if not self._cap or not self._cap.isOpened():
                time.sleep(1.0)
                self._auto_find_camera()
                continue

            ok, frame = self._cap.read()
            if not ok or frame is None:
                fail_count += 1
                if fail_count > 10:
                    self._auto_find_camera()
                    fail_count = 0
                time.sleep(0.05)
                continue

            fail_count = 0
            # Normalize all camera hardware frames to fixed NATIVE_W x NATIVE_H (1280x720)
            frame = cv2.resize(frame, (1280, 720))
            frame = cv2.flip(frame, 1)
            self.frame_ready.emit(frame)
            time.sleep(1 / STREAM_FPS)

        self._release_camera()

    def _auto_find_camera(self) -> bool:
        """Tries requested camera_idx first, then fallback indices 0..3."""
        candidates = [self.camera_idx] + [i for i in range(4) if i != self.camera_idx]
        for idx in candidates:
            if self._open_camera(idx):
                return True
        return False

    def _open_camera(self, idx: int) -> bool:
        self._release_camera()
        for backend in [cv2.CAP_DSHOW, cv2.CAP_ANY]:
            try:
                cap = cv2.VideoCapture(idx, backend)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                    cap.set(cv2.CAP_PROP_FPS, STREAM_FPS)
                    # Verify we can actually read a valid frame
                    ret, test_frame = cap.read()
                    if ret and test_frame is not None:
                        self._cap = cap
                        self.camera_idx = idx
                        print(f"✔ Camera {idx} opened successfully.")
                        return True
                cap.release()
            except Exception:
                pass
        return False

    def _release_camera(self):
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def switch_camera(self, idx: int):
        self.camera_idx = idx
        if self._open_camera(idx):
            self.camera_changed.emit(idx)

    def list_cameras(self) -> list:
        cams = [{"index": self.camera_idx, "name": f"Camera {self.camera_idx} (Active)"}]
        for i in range(4):
            if i != self.camera_idx:
                cams.append({"index": i, "name": f"Camera {i}"})
        return cams

    def stop(self):
        self.running = False
        self.wait()
