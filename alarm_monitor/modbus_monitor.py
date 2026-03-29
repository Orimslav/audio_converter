"""
modbus_monitor.py – Polls a single Modbus TCP coil at a fixed interval.

Replicates ModbusMonitor.cs behaviour:
  - connect timeout  : 1500 ms
  - read timeout     : 1200 ms
  - goes offline after 3 consecutive failures
  - reconnect delay  : 800 ms
  - unit ID          : 1 (standard for Modbus TCP)
"""

import logging
import threading
from typing import Callable, Optional

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

log = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 1.5
OFFLINE_AFTER_FAILURES = 3
RECONNECT_DELAY_S = 0.8


class ModbusMonitor:
    def __init__(
        self,
        ip: str,
        port: int,
        coil_address: int,
        poll_ms: int,
    ) -> None:
        self._ip = ip
        self._port = port
        self._coil_address = coil_address
        self._poll_s = poll_ms / 1000.0

        self.on_coil_value: Optional[Callable[[bool], None]] = None
        self.on_connection_state: Optional[Callable[[bool], None]] = None

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="ModbusMonitor")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    # ------------------------------------------------------------------ #

    def _set_online(self, current: list, new_state: bool) -> None:
        """Fire on_connection_state only when the state actually changes."""
        if current[0] == new_state:
            return
        current[0] = new_state
        if self.on_connection_state:
            self.on_connection_state(new_state)

    def _loop(self) -> None:
        online_state = [None]
        self._set_online(online_state, False)

        failures = 0

        while not self._stop_event.is_set():
            client = ModbusTcpClient(
                host=self._ip,
                port=self._port,
                timeout=CONNECT_TIMEOUT_S,
            )

            try:
                connected = client.connect()
                if not connected:
                    raise ConnectionError("connect() returned False")

                failures = 0
                self._set_online(online_state, True)
                log.info("Modbus connected to %s:%d, polling coil %d",
                         self._ip, self._port, self._coil_address)

                while not self._stop_event.is_set():
                    try:
                        result = client.read_coils(
                            address=self._coil_address,
                            count=1,
                            device_id=1,
                        )

                        if result.isError():
                            raise ModbusException(f"Read error: {result}")

                        coil_value: bool = bool(result.bits[0])
                        failures = 0

                        if self.on_coil_value:
                            self.on_coil_value(coil_value)

                    except Exception as exc:
                        failures += 1
                        log.warning("Modbus read failed (failure %d/%d): %s",
                                    failures, OFFLINE_AFTER_FAILURES, exc)
                        if failures >= OFFLINE_AFTER_FAILURES:
                            self._set_online(online_state, False)
                        break

                    self._stop_event.wait(timeout=self._poll_s)

            except Exception as exc:
                failures += 1
                log.warning("Modbus connect failed (failure %d/%d): %s",
                            failures, OFFLINE_AFTER_FAILURES, exc)
                if failures >= OFFLINE_AFTER_FAILURES:
                    self._set_online(online_state, False)

            finally:
                try:
                    client.close()
                except Exception:
                    pass

            if not self._stop_event.is_set():
                self._stop_event.wait(timeout=RECONNECT_DELAY_S)

        self._set_online(online_state, False)
