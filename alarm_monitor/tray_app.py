"""
tray_app.py – System tray icon and application orchestration.

Behaviour:
  - Gold icon when Modbus is online, gray when offline
  - Alarm popup + looping sound on AlarmActivated
  - Mute stops sound (popup stays open)
  - AlarmCleared closes popup and stops sound
  - Context menu: Test Alarm, Settings, Exit
"""

import logging
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Optional

from PIL import Image, ImageDraw

import settings as cfg_module
from alarm_form import AlarmForm
from alarm_state_machine import AlarmStateMachine
from modbus_monitor import ModbusMonitor
from sound_service import SoundService

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(threadName)s] %(levelname)s: %(message)s",
)
log = logging.getLogger(__name__)

try:
    import pystray
    _pystray_ok = True
except ImportError:
    _pystray_ok = False
    log.warning("pystray not available – tray icon disabled")


# ------------------------------------------------------------------ #
# Icon drawing                                                          #
# ------------------------------------------------------------------ #

def _create_icon_image(color: str) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = 2
    draw.ellipse([margin, margin, size - margin, size - margin], fill=color)

    scale = size / 16
    bolt = [
        (8 * scale, 2 * scale),
        (6 * scale, 8 * scale),
        (9 * scale, 8 * scale),
        (7 * scale, 14 * scale),
        (11 * scale, 7 * scale),
        (8 * scale, 7 * scale),
    ]
    draw.polygon(bolt, fill="black")
    return img


ICON_ONLINE = _create_icon_image("#FFD700")   # gold
ICON_OFFLINE = _create_icon_image("#808080")  # gray


# ------------------------------------------------------------------ #
# Settings dialog                                                       #
# ------------------------------------------------------------------ #

class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, on_saved) -> None:
        super().__init__(parent)
        self.title("Settings – Alarm Monitor")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.deiconify()
        self.grab_set()

        config = cfg_module.load()
        pad = {"padx": 10, "pady": 6}

        tk.Label(self, text="Modbus IP address:").grid(row=0, column=0, sticky="e", **pad)
        self._ip_var = tk.StringVar(value=config["modbus_ip"])
        tk.Entry(self, textvariable=self._ip_var, width=20).grid(row=0, column=1, **pad)

        tk.Label(self, text="Port:").grid(row=1, column=0, sticky="e", **pad)
        self._port_var = tk.StringVar(value=str(config["modbus_port"]))
        tk.Entry(self, textvariable=self._port_var, width=10).grid(row=1, column=1, sticky="w", **pad)

        tk.Label(self, text="Coil address:").grid(row=2, column=0, sticky="e", **pad)
        self._coil_var = tk.StringVar(value=str(config["coil_address"]))
        tk.Entry(self, textvariable=self._coil_var, width=10).grid(row=2, column=1, sticky="w", **pad)

        tk.Label(self, text="Poll interval (ms):").grid(row=3, column=0, sticky="e", **pad)
        self._poll_var = tk.StringVar(value=str(config["poll_ms"]))
        tk.Entry(self, textvariable=self._poll_var, width=10).grid(row=3, column=1, sticky="w", **pad)

        tk.Label(self, text="Alarm text:").grid(row=4, column=0, sticky="e", **pad)
        self._alarm_text_var = tk.StringVar(value=config["alarm_text"])
        tk.Entry(self, textvariable=self._alarm_text_var, width=30).grid(row=4, column=1, sticky="w", **pad)

        btn_frame = tk.Frame(self)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=10)

        tk.Button(btn_frame, text="Save", width=10, command=lambda: self._save(on_saved)).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Cancel", width=10, command=self.destroy).pack(side=tk.LEFT, padx=5)

        self._center(parent)

    def _center(self, parent: tk.Tk) -> None:
        self.update_idletasks()
        pw = parent.winfo_screenwidth()
        ph = parent.winfo_screenheight()
        w = self.winfo_width()
        h = self.winfo_height()
        self.geometry(f"+{(pw - w) // 2}+{(ph - h) // 2}")

    def _save(self, on_saved) -> None:
        try:
            port = int(self._port_var.get())
            coil = int(self._coil_var.get())
            poll = int(self._poll_var.get())
        except ValueError:
            messagebox.showerror("Error", "Port, coil and poll must be integers.", parent=self)
            return

        ip = self._ip_var.get().strip()
        if not ip:
            messagebox.showerror("Error", "Enter the Modbus IP address.", parent=self)
            return

        config = {
            "modbus_ip": ip,
            "modbus_port": port,
            "coil_address": coil,
            "poll_ms": poll,
            "alarm_text": self._alarm_text_var.get(),
        }
        try:
            cfg_module.save(config)
        except OSError as exc:
            messagebox.showerror("Error", f"Could not save config.json:\n{exc}", parent=self)
            return
        self.destroy()
        on_saved(config)


# ------------------------------------------------------------------ #
# Main tray application                                                 #
# ------------------------------------------------------------------ #

class TrayApp:
    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._sound = SoundService()
        self._alarm_sm = AlarmStateMachine()
        self._modbus: Optional[ModbusMonitor] = None
        self._alarm_window: Optional[AlarmForm] = None
        self._tray_icon: Optional["pystray.Icon"] = None
        self._tray_thread: Optional[threading.Thread] = None

        # Wire up state machine callbacks (all marshalled to UI thread)
        self._alarm_sm.on_alarm_activated = self._post(self._on_alarm_activated)
        self._alarm_sm.on_alarm_cleared   = self._post(self._on_alarm_cleared)
        self._alarm_sm.on_alarm_muted     = self._post(self._on_alarm_muted)

        self._start_modbus()
        self._start_tray()

    # ---------------------------------------------------------------- #
    # Thread-safe UI dispatch                                            #
    # ---------------------------------------------------------------- #

    def _post(self, fn):
        """Wrap a callback so it always runs on the tkinter main thread."""
        def wrapper(*args, **kwargs):
            try:
                self._root.after(0, fn, *args, **kwargs)
            except Exception as e:
                log.error("_post scheduling failed for %s: %s", fn.__name__, e)
        return wrapper

    # ---------------------------------------------------------------- #
    # Modbus                                                             #
    # ---------------------------------------------------------------- #

    def _start_modbus(self) -> None:
        config = cfg_module.load()
        log.info("Starting Modbus monitor: %s:%d coil=%d poll=%dms",
                 config["modbus_ip"], config["modbus_port"],
                 config["coil_address"], config["poll_ms"])
        self._modbus = ModbusMonitor(
            ip=config["modbus_ip"],
            port=config["modbus_port"],
            coil_address=config["coil_address"],
            poll_ms=config["poll_ms"],
        )
        self._modbus.on_coil_value = self._on_coil_value_debug
        self._modbus.on_connection_state = self._post(self._on_connection_state)
        self._modbus.start()

    def _on_coil_value_debug(self, value: bool) -> None:
        """Forward coil value to state machine; log only on change."""
        if not hasattr(self, "_last_coil") or self._last_coil != value:
            log.info("Coil value changed → %s", value)
            self._last_coil = value
        self._alarm_sm.on_polled_value(value)

    def _stop_modbus(self) -> None:
        if self._modbus:
            # Detach callbacks first: the old thread reports "offline" as it ends,
            # which can arrive after the new monitor is already online.
            self._modbus.on_coil_value = lambda _value: None
            self._modbus.on_connection_state = lambda _online: None
            self._modbus.stop()
            self._modbus = None

    # ---------------------------------------------------------------- #
    # Tray icon                                                          #
    # ---------------------------------------------------------------- #

    def _start_tray(self) -> None:
        if not _pystray_ok:
            return

        menu = pystray.Menu(
            pystray.MenuItem("Test Alarm", self._test_alarm),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Settings", self._open_settings),
            pystray.MenuItem("Exit", self._exit_app),
        )

        self._tray_icon = pystray.Icon(
            name="AlarmMonitor",
            icon=ICON_OFFLINE,
            title="Alarm Monitor (offline)",
            menu=menu,
        )

        self._tray_thread = threading.Thread(
            target=self._tray_icon.run,
            daemon=True,
            name="TrayIcon",
        )
        self._tray_thread.start()

    def _set_tray(self, online: bool) -> None:
        if not self._tray_icon:
            return
        if online:
            self._tray_icon.icon = ICON_ONLINE
            self._tray_icon.title = "Alarm Monitor (online)"
        else:
            self._tray_icon.icon = ICON_OFFLINE
            self._tray_icon.title = "Alarm Monitor (offline)"

    # ---------------------------------------------------------------- #
    # Connection state                                                   #
    # ---------------------------------------------------------------- #

    def _on_connection_state(self, online: bool) -> None:
        log.info("Connection state → %s", "online" if online else "offline")
        self._set_tray(online)

    # ---------------------------------------------------------------- #
    # Alarm state machine callbacks (run on UI thread)                   #
    # ---------------------------------------------------------------- #

    def _on_alarm_activated(self) -> None:
        log.info("_on_alarm_activated called")
        try:
            if self._alarm_window and self._alarm_window.winfo_exists():
                log.info("AlarmForm already open – bringing to front")
                self._alarm_window.bring_to_front()
                return

            self._alarm_window = None  # clear stale reference
            self._sound.start_loop()

            # On Windows, a Toplevel may not appear if its parent is hidden.
            # Briefly deiconify the root so the child window is created properly,
            # then immediately withdraw it again.
            self._root.deiconify()
            alarm_text = cfg_module.load().get("alarm_text", "!!! Alarm !!!")
            self._alarm_window = AlarmForm(self._root, on_ack=self._alarm_sm.ack_mute, alarm_text=alarm_text)
            self._root.withdraw()

            log.info("AlarmForm created and shown")
        except Exception as e:
            log.exception("Error in _on_alarm_activated: %s", e)

    def _on_alarm_muted(self) -> None:
        log.info("_on_alarm_muted called")
        self._sound.stop()

    def _on_alarm_cleared(self) -> None:
        log.info("_on_alarm_cleared called")
        self._sound.stop()
        if self._alarm_window and self._alarm_window.winfo_exists():
            self._alarm_window.destroy()
        self._alarm_window = None

    # ---------------------------------------------------------------- #
    # Test alarm (tray menu item)                                        #
    # ---------------------------------------------------------------- #

    def _test_alarm(self, *_) -> None:
        """Simulate a short coil pulse through the full alarm pipeline (state machine + sound + UI)."""
        log.info("Test Alarm triggered from tray menu")
        # Must run on UI thread; on_polled_value is thread-safe but its callback
        # schedules via root.after – posting from main thread is fine.
        self._root.after(0, self._run_test_alarm)

    def _run_test_alarm(self) -> None:
        if self._alarm_sm.is_active:
            return  # never start the clear delay of an alarm that is already on
        self._alarm_sm.on_polled_value(True)
        # Start the clear delay right away, so the test also ends without a device.
        # A real coil=1 cancels the delay and keeps the alarm on.
        self._alarm_sm.on_polled_value(False)

    # ---------------------------------------------------------------- #
    # Settings                                                           #
    # ---------------------------------------------------------------- #

    def _open_settings(self, *_) -> None:
        self._root.after(0, self._show_settings_dialog)

    def _show_settings_dialog(self) -> None:
        def on_saved(new_config: dict) -> None:
            self._stop_modbus()
            self._start_modbus()

        SettingsDialog(self._root, on_saved)

    # ---------------------------------------------------------------- #
    # Exit                                                               #
    # ---------------------------------------------------------------- #

    def _exit_app(self, *_) -> None:
        self._root.after(0, self._shutdown)

    def _shutdown(self) -> None:
        self._stop_modbus()
        self._sound.stop()
        if self._alarm_window and self._alarm_window.winfo_exists():
            self._alarm_window.destroy()
        if self._tray_icon:
            self._tray_icon.stop()
        self._root.quit()
