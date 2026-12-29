# Alarm Monitor – Python

Tray application that polls one Modbus TCP coil and shows an alarm popup with a looping sound.

## Run

```bash
cd alarm_monitor
venv\Scripts\python main.py
```

The application runs as a **tray icon** (no main window).
Right-click the tray icon → Settings / Test Alarm / Exit.

## Installation (first time)

```bash
python -m venv venv
venv\Scripts\pip install -r requirements.txt
```

## Configuration

Right-click the tray icon → **Settings** to change the IP address and the other values.
The application reconnects as soon as you save; no restart is needed.
You can also edit `config.json` by hand, then restart the application.

| Key           | Default        | Description                        |
|---------------|----------------|------------------------------------|
| modbus_ip     | 10.10.10.10    | Modbus TCP server IP address       |
| modbus_port   | 502            | Port                               |
| coil_address  | 3              | Coil register (0-based)            |
| poll_ms       | 150            | Poll interval in ms                |
| alarm_text    | !!! Alarm !!!  | Text displayed in the alarm popup  |

## Application behaviour

| Event                      | Action                                                        |
|----------------------------|---------------------------------------------------------------|
| Coil = 1                   | Shows popup, starts looping sound                             |
| Button 🔇 or Enter         | Mutes sound (popup stays open)                                |
| Coil = 0 (3 seconds)       | Closes popup, stops sound                                     |
| X button on popup          | Closes popup (sound keeps playing, popup reopens on next alarm) |
| Modbus offline             | Tray icon gray                                                |
| Modbus online              | Tray icon gold                                                |

## Project structure

```
alarm_monitor/
  main.py                – entry point
  modbus_monitor.py      – Modbus TCP polling (pymodbus, parameter device_id)
  alarm_state_machine.py – alarm state machine
  alarm_form.py          – popup window with logo and alarm text
  sound_service.py       – alarm.wav looping playback (pygame)
  tray_app.py            – tray icon, Settings dialog, Test Alarm
  settings.py            – load/save config.json
  config.json            – configuration
  alarm.wav              – alarm sound
  img/                   – logos (orimslav_logo_transparent.png used in popup)
  requirements.txt
```

## Hardware – ESP32 (Modbus slave)

- Waveshare ESP32-S3-ETH + W5500 Ethernet
- IP: 10.10.10.10, port 502
- Coil 3 = 1 when audio amplitude > 300 (AMP_ON threshold)
- Coil 3 = 0 when amplitude < 80 (AMP_OFF) for 500 ms
- W5500 has **8 TCP sockets**, so at most 8 clients can be connected at once

## Dependencies

| Package   | Version | Purpose                     |
|-----------|---------|-----------------------------|
| pymodbus  | ≥3.10.0 | Modbus TCP client           |
| pygame    | ≥2.5.0  | WAV playback                |
| pystray   | ≥0.19.0 | Tray icon                   |
| Pillow    | ≥10.0.0 | Icon drawing and logo       |

## Development notes

- **pymodbus 3.10+**: slave ID parameter is `device_id`, not `slave`
  ```python
  client.read_coils(address=3, count=1, device_id=1)
  ```
- **Tkinter + Windows**: `root.withdraw()` prevents Toplevel windows from appearing.
  Workaround: call `root.deiconify()` before creating `AlarmForm`, then `root.withdraw()`.
- **Test Alarm** in the tray menu goes through the state machine (`on_polled_value(True)`) –
  mute works, window closes automatically after 3 seconds (when real coil = 0).
  Without a connected device nothing reports coil = 0, so the test alarm stays active: mute it and close
  the window. The next test works after a device connects or the application restarts.
