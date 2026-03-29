# AudioConverter – Audio Alarm Monitor

A system for detecting an audio signal on a PC and triggering a visual and audible alarm across the network.

## How it works

```
Audio signal (jack cable)
      ↓
[ESP32-S3 ADC pin IO17]  ← 100nF capacitor + 10k/10k voltage divider
      ↓
[Audio detection – amplitude analysis, 300 samples]
      ↓
[Modbus TCP Server – 10.10.10.10:502]
   └─ Coil 3: bool (0 = OK, 1 = ALARM)
      ↓
[Modbus TCP Client – C# or Python]
      ↓
[AlarmStateMachine]
   ├─ AlarmActivated  → popup + looping sound
   ├─ AlarmMuted      → popup without sound
   └─ AlarmCleared    → popup closed
```

## Components

### 1. ESP32-S3 Firmware (Arduino)
Runs on a **Waveshare ESP32-S3-ETH** board with W5500 Ethernet.
Reads audio amplitude from ADC pin IO17 and exposes alarm state as Modbus TCP coil 3.

See [`20251216_audio_modbus_esp32s3_ModbusTCPSlave/`](20251216_audio_modbus_esp32s3_ModbusTCPSlave/)

### 2. C# WinForms Application (Windows)
Native Windows tray application.

See [`AlarmMonitor/`](AlarmMonitor/)

**Dependencies:** .NET 8.0, NModbus 3.0.81

### 3. Python Tkinter Application (cross-platform)
Cross-platform alternative to the C# app with identical behaviour.
Configuration is stored in `config.json` and editable via the Settings dialog.

See [`alarm_monitor/`](alarm_monitor/)

**Dependencies:** Python 3.10+, pymodbus, pygame, pystray, Pillow

## Configuration

| Parameter      | Value        |
|----------------|--------------|
| Modbus IP      | 10.10.10.10  |
| Modbus Port    | 502          |
| Coil address   | 3            |
| Poll interval  | 150 ms       |
| Unit ID        | 1            |

## Alarm state machine

```
[IDLE]
  ↓  Coil 3 = 1 (sustained > 100 ms)
[ACTIVE, NOT MUTED]   → popup + looping sound
  ↓  🔇 / Enter
[ACTIVE, MUTED]       → popup without sound
  ↓  Coil 3 = 0 (sustained > 500 ms) → 3 s clear delay
[IDLE]                → popup closed
```

## Hardware – ESP32-S3

| Parameter      | Value                     |
|----------------|---------------------------|
| Board          | Waveshare ESP32-S3-ETH    |
| Ethernet       | W5500 via SPI (GPIO 9–14) |
| ADC input      | IO17, 13-bit (0–8191)     |
| AMP_ON         | 300                       |
| AMP_OFF        | 80                        |
| DETECTION_TIME | 100 ms                    |
| RESET_TIME     | 500 ms                    |
| NUM_SAMPLES    | 300                       |

## Download

Pre-built Windows executable is available on the [Releases](https://github.com/Orimslav/audio_converter/releases) page.

Extract and run `AlarmMonitor.exe`. Keep `config.json` in the same folder — it is created automatically on first run.

## Release

A new release is built automatically by GitHub Actions when a version tag is pushed:

```bash
git tag v1.x.x
git push origin v1.x.x
```

The workflow builds `AlarmMonitor.exe` via PyInstaller on Windows and publishes it as a GitHub Release asset.

## Repository structure

```
AudioConverter/
├── README.md
├── README.sk.md
├── CLAUDE.md
├── INSTALACIA_ESP32S3.md
├── index.html                   # GitHub Pages
├── .gitignore
│
├── .github/workflows/
│   └── build-release.yml        # CI: build exe on v* tag
│
├── 20251216_audio_modbus_esp32s3_ModbusTCPSlave/
│   └── *.ino                    # Arduino firmware
│
├── AlarmMonitor/                # C# WinForms
│   ├── Program.cs
│   ├── TrayAppContext.cs
│   ├── ModbusMonitor.cs
│   ├── AlarmStateMachine.cs
│   ├── AlarmForm.cs
│   ├── SoundService.cs
│   ├── IconFactory.cs
│   └── alarm.wav
│
└── alarm_monitor/               # Python Tkinter
    ├── main.py
    ├── tray_app.py
    ├── modbus_monitor.py
    ├── alarm_state_machine.py
    ├── alarm_form.py
    ├── sound_service.py
    ├── settings.py
    ├── config.json
    ├── AlarmMonitor.spec
    ├── requirements.txt
    ├── alarm.wav
    └── img/
```
