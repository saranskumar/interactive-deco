"""
audio.py — Audio engine using Pygame Mixer for low-latency PCM playback
"""

import numpy as np
import pygame

from constants import SAMPLE_RATE, TONE_DURATION, VOLUME


class AudioEngine:
    def __init__(self):
        self.sounds: dict = {}
        self.active = False
        self._init_mixer()

    def _init_mixer(self):
        try:
            pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2)
            pygame.mixer.set_num_channels(16)
            self.active = True
            print("✔ Pygame Audio Engine initialized.")
        except Exception as e:
            print(f"✖ Failed to initialize Pygame audio: {e}")
            self.active = False

    def _generate_tone(self, freq: float):
        """Generates cosine-enveloped sine wave (Attack 80ms, Decay 100ms, Sustain 420ms)."""
        t = np.linspace(0, TONE_DURATION, int(SAMPLE_RATE * TONE_DURATION), False)
        attack = int(0.08 * SAMPLE_RATE)
        decay = int(0.10 * SAMPLE_RATE)
        sustain = max(0, len(t) - attack - decay)

        env = np.concatenate([
            0.5 * (1 - np.cos(np.pi * np.linspace(0, 1, attack))),
            np.ones(sustain),
            0.5 * (1 + np.cos(np.pi * np.linspace(0, 1, decay))),
        ])[:len(t)]

        # Fundamental sine wave + subtle 2nd harmonic
        wave = (np.sin(2 * np.pi * freq * t) + 0.02 * np.sin(2 * np.pi * freq * 2 * t)) * env
        mx = np.max(np.abs(wave))
        if mx > 0:
            wave /= mx

        stereo = np.int16(wave * VOLUME * 32767)
        stereo = np.column_stack((stereo, stereo))
        return pygame.sndarray.make_sound(stereo)

    def play(self, freq: float):
        if not self.active:
            return
        try:
            key = round(freq, 2)
            if key not in self.sounds:
                self.sounds[key] = self._generate_tone(freq)
            self.sounds[key].play()
        except Exception as e:
            print(f"Audio playback error for {freq}Hz: {e}")
