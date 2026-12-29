"""
alarm_state_machine.py – Alarm state machine (activate, mute, delayed clear).

State transitions:
  coil = 1  → cancel clear-delay, if not active: activate alarm
  coil = 0  → if active: start 3-second clear delay
  clear delay expires → deactivate alarm
  AckMute()  → mute sound (alarm window stays open until coil goes 0)
"""

import threading
from typing import Callable, Optional

CLEAR_DELAY_SECONDS = 3.0


class AlarmStateMachine:
    def __init__(self) -> None:
        self.is_active: bool = False
        self.is_muted: bool = False

        self.on_alarm_activated: Optional[Callable[[], None]] = None
        self.on_alarm_cleared: Optional[Callable[[], None]] = None
        self.on_alarm_muted: Optional[Callable[[], None]] = None

        self._clear_timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()

    def on_polled_value(self, value: bool) -> None:
        with self._lock:
            if value:
                # Coil = 1 → alarm active
                self._cancel_clear_delay()
                if not self.is_active:
                    self.is_active = True
                    self.is_muted = False
                    cb = self.on_alarm_activated
                else:
                    cb = None
            else:
                # Coil = 0 → start delayed clear if alarm is active
                if self.is_active:
                    self._start_clear_delay()
                cb = None

        if cb:
            cb()

    def ack_mute(self) -> None:
        with self._lock:
            if not self.is_active or self.is_muted:
                return
            self.is_muted = True
            cb = self.on_alarm_muted

        if cb:
            cb()

    # ------------------------------------------------------------------ #
    # Internal helpers (must be called while holding self._lock)          #
    # ------------------------------------------------------------------ #

    def _start_clear_delay(self) -> None:
        if self._clear_timer is not None:
            return  # already running
        self._clear_timer = threading.Timer(CLEAR_DELAY_SECONDS, self._on_clear_delay_expired)
        self._clear_timer.daemon = True
        self._clear_timer.start()

    def _cancel_clear_delay(self) -> None:
        if self._clear_timer is None:
            return
        self._clear_timer.cancel()
        self._clear_timer = None

    def _on_clear_delay_expired(self) -> None:
        with self._lock:
            # The timer may have been cancelled already (race condition guard)
            if self._clear_timer is None:
                return
            self._clear_timer = None
            self.is_active = False
            self.is_muted = False
            cb = self.on_alarm_cleared

        if cb:
            cb()
