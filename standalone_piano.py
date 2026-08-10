"""
standalone_piano.py — Single-file Interactive Piano
────────────────────────────────────────────────────
Run with:  python standalone_piano.py

Instructions:
 - Click & drag mouse on video window to draw key rectangles
 - Press 'p' to start Play Mode (motion triggers sounds!)
 - Press 'c' to return to Calibrate mode
 - Press 'd' to delete last drawn key
 - Press 'r' to reset all keys
 - Press 's' to save keys to disk ('piano_rois.npy'), 'l' to load
 - Press 'q' to quit
"""

import os
import time
from collections import deque
import cv2
import numpy as np
import pygame

# Suppress OpenCV C++ warning noise
os.environ["OPENCV_LOG_LEVEL"] = "OFF"
os.environ["OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS"] = "0"

# ---------------- Configuration ----------------
FPS = 30
TONE_DURATION = 0.6
MOTION_THRESHOLD = 1500
COOLDOWN_SECONDS = 0.55
SAMPLE_RATE = 44100
VOLUME = 0.4

# ---------------- Frequencies ----------------
OCTAVE_4 = [
    261.63, 277.18, 293.66, 311.13,  # C4 → D#4
    329.63, 349.23, 369.99, 392.00,  # E4 → G4
    415.30, 440.00, 466.16, 493.88   # G#4 → B4
]
OCTAVE_5 = [
    523.25, 554.37, 587.33, 622.25,
    659.26, 698.46, 739.99, 783.99,
    830.61, 880.00, 932.33, 987.77
]

DEFAULT_FREQUENCIES = OCTAVE_4 + OCTAVE_5
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# ---------------- Audio Initialization ----------------
pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2)
pygame.mixer.set_num_channels(16)


def generate_tone(freq, duration=TONE_DURATION, volume=VOLUME):
    """Generate a smooth cosine-enveloped tone."""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)

    attack = int(0.08 * SAMPLE_RATE)   # 80ms attack
    decay = int(0.10 * SAMPLE_RATE)    # 100ms decay
    sustain = max(0, len(t) - attack - decay)

    env = np.concatenate([
        0.5 * (1 - np.cos(np.pi * np.linspace(0, 1, attack))),
        np.ones(sustain),
        0.5 * (1 + np.cos(np.pi * np.linspace(0, 1, decay)))
    ])[:len(t)]

    wave = (np.sin(2 * np.pi * freq * t) + 0.02 * np.sin(2 * np.pi * freq * 2 * t)) * env
    mx = np.max(np.abs(wave))
    if mx > 0:
        wave /= mx

    audio = np.int16(wave * volume * 32767)
    audio = np.column_stack((audio, audio))
    return pygame.sndarray.make_sound(audio)


# ---------------- ROI Mouse Setup ----------------
rois = []
drawing = False
ix, iy = -1, -1
current_rect = None


WINDOW_NAME = "Interactive Piano — Calibrate / Play"


def win_to_frame(x, y, win_name=WINDOW_NAME, fw=1280, fh=720):
    try:
        r = cv2.getWindowImageRect(win_name)
        if r and r[2] > 0 and r[3] > 0:
            return int(x * fw / r[2]), int(y * fh / r[3])
    except Exception:
        pass
    return x, y


mode = "calibrate"
selected_roi_idx = -1


def mouse_callback(event, x, y, flags, param):
    global drawing, ix, iy, current_rect, rois, selected_roi_idx, mode

    # Deletion, selection, and drawing are ONLY allowed in calibrate mode!
    if mode != "calibrate":
        drawing = False
        current_rect = None
        return

    fx, fy = win_to_frame(x, y)

    # Right-click inside any key to delete that individual key
    if event == cv2.EVENT_RBUTTONDOWN:
        for idx in range(len(rois) - 1, -1, -1):
            rx1, ry1, rx2, ry2 = rois[idx]
            if rx1 <= fx <= rx2 and ry1 <= fy <= ry2:
                removed = rois.pop(idx)
                selected_roi_idx = -1
                print(f"🗑 Deleted Key #{idx + 1}: {removed}")
                return

    elif event == cv2.EVENT_LBUTTONDOWN:
        drawing = True
        ix, iy = fx, fy
        # Check if clicked inside an existing key to select it individually
        selected_roi_idx = -1
        for idx in range(len(rois) - 1, -1, -1):
            rx1, ry1, rx2, ry2 = rois[idx]
            if rx1 <= fx <= rx2 and ry1 <= fy <= ry2:
                selected_roi_idx = idx
                print(f"🎯 Selected Key #{idx + 1}: {rois[idx]}")
                break

    elif event == cv2.EVENT_MOUSEMOVE and drawing:
        current_rect = (ix, iy, fx, fy)

    elif event == cv2.EVENT_LBUTTONUP:
        drawing = False
        if current_rect:
            x1, x2 = sorted([current_rect[0], current_rect[2]])
            y1, y2 = sorted([current_rect[1], current_rect[3]])
            if (x2 - x1) > 20 and (y2 - y1) > 20:
                rois.append((x1, y1, x2, y2))
                selected_roi_idx = len(rois) - 1
                print(f"✔ Added Key #{len(rois)}: {(x1, y1, x2, y2)}")
        current_rect = None


# ---------------- Interactive Piano Engine ----------------
class InteractivePiano:
    def __init__(self, freqs=None):
        self.freqs = freqs if freqs else DEFAULT_FREQUENCIES
        self.sounds = [generate_tone(f) for f in self.freqs]
        self.last_triggered = []
        self.motion_deque = []
        self.prev_gray = None

    def ensure_roi_state(self):
        n = len(rois)
        while len(self.last_triggered) < n:
            self.last_triggered.append(0.0)
        while len(self.motion_deque) < n:
            self.motion_deque.append(deque(maxlen=3))

    def process_frame(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (7, 7), 0)

        if self.prev_gray is None or self.prev_gray.shape != gray.shape:
            self.prev_gray = gray.copy()
            return frame

        diff = cv2.absdiff(self.prev_gray, gray)
        _, motion_mask = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)
        self.prev_gray = gray.copy()

        self.ensure_roi_state()
        overlay = frame.copy()
        now = time.time()
        fh, fw = frame.shape[:2]

        for i, (x1, y1, x2, y2) in enumerate(rois):
            x1c, x2c = max(0, x1), min(fw, x2)
            y1c, y2c = max(0, y1), min(fh, y2)
            if x2c <= x1c or y2c <= y1c:
                continue

            roi_mask = motion_mask[y1c:y2c, x1c:x2c]
            motion_sum = int(np.sum(roi_mask) / 255)
            self.motion_deque[i].append(motion_sum)
            smooth_motion = int(np.mean(self.motion_deque[i])) if self.motion_deque[i] else motion_sum

            area_px = (x2c - x1c) * (y2c - y1c)
            thresh = min(MOTION_THRESHOLD, max(200, int(area_px * 0.06)))

            can_trigger = (now - self.last_triggered[i]) >= COOLDOWN_SECONDS
            triggered = False

            if smooth_motion > thresh and can_trigger:
                triggered = True
                self.last_triggered[i] = now
                sound_idx = i % len(self.sounds)
                self.sounds[sound_idx].play()

            color = (0, 255, 0) if triggered else (0, 0, min(255, int(255 * smooth_motion / (thresh * 3))))
            thickness = -1 if triggered else 2
            cv2.rectangle(overlay, (x1, y1), (x2, y2), color, thickness)

            note_idx = i % 12
            octave_num = 4 + (i // 12)
            note_name = f"{NOTE_NAMES[note_idx]}{octave_num}"
            freq = self.freqs[i % len(self.freqs)]
            cv2.putText(
                overlay, f"{note_name} ({freq:.0f}Hz)", (x1 + 4, y1 + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA
            )

        return cv2.addWeighted(overlay, 0.7, frame, 0.3, 0)


# ---------------- Camera Helper ----------------
def open_camera():
    for idx in range(4):
        for backend in [cv2.CAP_MSMF, cv2.CAP_DSHOW, cv2.CAP_ANY]:
            try:
                cap = cv2.VideoCapture(idx, backend)
                if cap.isOpened():
                    ret, test_frame = cap.read()
                    if ret and test_frame is not None:
                        print(f"✔ Camera opened on index {idx}")
                        return cap
                    cap.release()
            except Exception:
                pass
    return None


# ---------------- Main Function ----------------
def main():
    global rois, current_rect, mode, selected_roi_idx
    cap = open_camera()
    if not cap:
        print("✖ Cannot open any camera feed. Exiting.")
        return

    piano = InteractivePiano()
    mode = "calibrate"

    window_name = "Interactive Piano — Calibrate / Play"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 1280, 720)
    cv2.setMouseCallback(window_name, mouse_callback)

    print("=" * 60)
    print("🎹 Interactive Piano Controls:")
    print(" - Click & Drag Mouse : Draw key rectangles on screen")
    print(" - 'p' : Start PLAY mode (wave hand over keys to play notes!)")
    print(" - 'c' : Back to CALIBRATE mode")
    print(" - 'd' : Delete last drawn key")
    print(" - 'r' : Reset all keys")
    print(" - 's' : Save keys to 'piano_rois.npy'")
    print(" - 'l' : Load keys from 'piano_rois.npy'")
    print(" - 'q' : Quit")
    print("=" * 60)

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            time.sleep(0.01)
            continue

        frame = cv2.flip(frame, 1)
        frame = cv2.resize(frame, (1280, 720))
        vis = frame.copy()

        # Draw active drag rectangle
        if current_rect:
            rx1, ry1, rx2, ry2 = current_rect
            x1, x2 = sorted([rx1, rx2])
            y1, y2 = sorted([ry1, ry2])
            cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 255), 2)

        # Draw existing keys
        for i, (x1, y1, x2, y2) in enumerate(rois):
            is_sel = (i == selected_roi_idx)
            color = (0, 255, 255) if is_sel else (200, 200, 200)
            thickness = 3 if is_sel else 2
            cv2.rectangle(vis, (x1, y1), (x2, y2), color, thickness)
            lbl = f"Key {i+1} [Selected]" if is_sel else f"Key {i+1}"
            cv2.putText(vis, lbl, (x1 + 6, y1 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        mode_col = (0, 255, 0) if mode == "play" else (0, 215, 255)
        cv2.putText(vis, f"Mode: {mode.upper()}", (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, mode_col, 2)

        display = piano.process_frame(frame) if mode == "play" else vis
        cv2.imshow(window_name, display)

        key = cv2.waitKey(int(1000 / FPS)) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('p'):
            if len(rois) == 0:
                print("⚠ Draw at least 1 key before entering PLAY mode!")
            else:
                mode = "play"
                piano.prev_gray = None
                piano.last_triggered = [0.0] * len(rois)
                piano.motion_deque = []
                print("▶ PLAY Mode active — move hand over keys!")
        elif key == ord('c'):
            mode = "calibrate"
            print("✏ CALIBRATE Mode active — draw keys with mouse.")
        elif key in (ord('d'), 8, 127, 255) and mode == "calibrate":
            if 0 <= selected_roi_idx < len(rois):
                removed = rois.pop(selected_roi_idx)
                print(f"🗑 Deleted Selected Key #{selected_roi_idx + 1}: {removed}")
                selected_roi_idx = -1
            elif rois:
                removed = rois.pop()
                print(f"🗑 Deleted Last Key #{len(rois) + 1}: {removed}")
        elif key == ord('r'):
            rois = []
            selected_roi_idx = -1
            piano.prev_gray = None
            piano.last_triggered = []
            piano.motion_deque = []
            print("Reset all keys.")
        elif key == ord('s'):
            np.save("piano_rois.npy", np.array(rois, dtype=object))
            print(f"Saved {len(rois)} keys to piano_rois.npy")
        elif key == ord('l'):
            try:
                loaded = np.load("piano_rois.npy", allow_pickle=True)
                rois = [tuple(map(int, r)) for r in loaded]
                print(f"Loaded {len(rois)} keys from piano_rois.npy")
            except Exception as e:
                print("Failed to load keys:", e)

    cap.release()
    cv2.destroyAllWindows()
    pygame.quit()


if __name__ == "__main__":
    main()
