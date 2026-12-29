"""
sound_service.py – Looping WAV playback using pygame.mixer.

start_loop() repeats the sound until stop() is called.
"""

import os
import threading

_pygame_ok = False

try:
    import pygame
    pygame.mixer.init()
    _pygame_ok = True
except Exception:
    pass

WAV_PATH = os.path.join(os.path.dirname(__file__), "alarm.wav")


class SoundService:
    def __init__(self, wav_path: str = WAV_PATH) -> None:
        self._wav_path = wav_path
        self._playing = False
        self._lock = threading.Lock()
        self._sound = None

        if _pygame_ok:
            try:
                self._sound = pygame.mixer.Sound(self._wav_path)
            except Exception:
                pass

    def start_loop(self) -> None:
        with self._lock:
            if self._playing:
                return
            self._playing = True

        if self._sound and _pygame_ok:
            try:
                self._sound.play(loops=-1)  # -1 = loop forever
            except Exception:
                with self._lock:
                    self._playing = False

    def stop(self) -> None:
        with self._lock:
            if not self._playing:
                return
            self._playing = False

        if self._sound and _pygame_ok:
            try:
                self._sound.stop()
            except Exception:
                pass
