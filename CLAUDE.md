# AudioConverter — CLAUDE.md

## Prehľad projektu

**AudioConverter** je systém na detekciu audio signálu a správu alarmu.
Skladá sa z troch hlavných komponentov:

1. **ESP32-S3 Firmware (Arduino)** — hardvér, detekuje audio, exponuje stav cez Modbus TCP
2. **C# WinForms aplikácia (AlarmMonitor)** — natívna Windows aplikácia
3. **Python Tkinter aplikácia (alarm_monitor)** — cross-platform klon C# aplikácie (vytvorená spoločne s Claude)

## Architektúra a tok dát

```
Audio signál (jack kábel)
      ↓
[ESP32-S3 ADC pin IO17]  ← 100nF kondenzátor + delič 10k/10k
      ↓
[Audio detekcia — amplitúdová analýza, 300 vzoriek]
      ↓
[Modbus TCP Server — 10.10.10.10:502]
   └─ Coil 3: bool (0 = OK, 1 = ALARM)
      ↓
[Modbus TCP Klient — C# alebo Python]
      ↓
[AlarmStateMachine]
      ├─ AlarmActivated  → popup + zvuk
      ├─ AlarmMuted      → popup bez zvuku
      └─ AlarmCleared    → zatvorenie popup
```

## Štruktúra súborov

```
AudioConverter/
├── README.md                                        # English readme
├── README.sk.md                                     # Slovak readme
├── CLAUDE.md                                        # tento súbor
├── INSTALACIA_ESP32S3.md                            # návod na setup ESP32
├── index.html                                       # GitHub Pages webstránka
├── .gitignore
│
├── .github/workflows/
│   └── build-release.yml                           # GitHub Actions: build exe pri tagu v*
│
├── 20251216_audio_modbus_esp32s3_ModbusTCPSlave/
│   └── *.ino                                        # Arduino firmware
│
├── AlarmMonitor/                                    # C# WinForms
│   ├── Program.cs
│   ├── TrayAppContext.cs                            # orchestrator
│   ├── ModbusMonitor.cs                             # Modbus TCP klient
│   ├── AlarmStateMachine.cs                         # stavový automat
│   ├── AlarmForm.cs                                 # alarm popup
│   ├── SoundService.cs                              # WAV prehrávanie
│   ├── IconFactory.cs                               # dynamické tray ikony
│   └── alarm.wav
│
└── alarm_monitor/                                   # Python Tkinter (vytvorené s Claude)
    ├── main.py
    ├── tray_app.py                                  # orchestrator
    ├── modbus_monitor.py                            # Modbus TCP klient
    ├── alarm_state_machine.py                       # stavový automat
    ├── alarm_form.py                                # alarm popup
    ├── sound_service.py                             # pygame WAV prehrávanie
    ├── settings.py                                  # config.json manager
    ├── config.json                                  # konfigurácia
    ├── AlarmMonitor.spec                            # PyInstaller spec
    ├── requirements.txt
    ├── alarm.wav
    └── img/                                         # loga (orimslav)
```

## Konfigurácia (zdieľaná pre C# aj Python)

| Parameter      | Hodnota         |
|----------------|-----------------|
| Modbus IP      | 10.10.10.10     |
| Modbus Port    | 502             |
| Coil adresa    | 3               |
| Poll interval  | 150 ms          |
| Unit ID        | 1               |

**Python** ukladá konfiguráciu do `alarm_monitor/config.json` (meniteľné cez Settings dialog).
**C#** má konfiguráciu hardcoded v `TrayAppContext.cs`.

Python `config.json` obsahuje aj `alarm_text` — text zobrazený v alarm popupe (default `"!!! Alarm !!!"`).

## Hardvér — ESP32-S3

- Board: **Waveshare ESP32-S3-ETH** (nie klasický ESP32!)
- Ethernet: W5500 cez SPI (GPIO 9–14)
- ADC: **13-bit** (rozsah 0–8191), vstup na **IO17**
- Max TCP socketov (W5500): 8

### Kľúčové parametre firmvéru

```cpp
AMP_ON        = 300    // alarm activation threshold
AMP_OFF       = 80     // deactivation threshold (hysteresis)
DETECTION_TIME = 100   // ms — how long AMP must be > AMP_ON
RESET_TIME     = 500   // ms — how long AMP must be < AMP_OFF
NUM_SAMPLES    = 300   // ADC samples per measurement
```

## Stavový automat alarmu

```
[IDLE / OFFLINE]
      ↓  Coil 3 = 1 (> DETECTION_TIME)
[ACTIVE, NOT_MUTED]     → popup + zvuk v slučke
      ↓  🔇 / Enter
[ACTIVE, MUTED]         → popup bez zvuku
      ↓  Coil 3 = 0 (> RESET_TIME = 500ms) → čaká 3s clear delay
[IDLE]                  → popup zavretý
```

## Závislosti

### C# (AlarmMonitor)
- .NET 8.0 WinForms
- NModbus 3.0.81

### Python (alarm_monitor)
- Python 3.10+
- pymodbus >= 3.6.0
- pygame >= 2.5.0
- pystray >= 0.19.0
- Pillow >= 10.0.0

### Arduino (firmware)
- ModbusTCPSlave (Arduino library)
- Ethernet, SPI (built-in ESP32 core)

## Dôležité poznámky pre vývoj

- Python aplikácia je **1:1 klon** C# aplikácie — rovnaká logika, rovnaké správanie
- Pri zmene logiky v jednej aplikácii treba zvážiť zmenu aj v druhej
- `root.withdraw()` na Windows nefunguje správne pre Toplevel — root okno je 1×1 px, off-screen, transparent
- Modbus polling beží na **daemon thread** — všetky UI operácie musia ísť cez `root.after()` (Python) alebo `SynchronizationContext` (C#)
- Reconnect logika: 3 zlyhania → offline, 800ms delay pred reconnectom
- Timeouty: connect 1500ms, read 1200ms
- pymodbus 3.12+ používa parameter `device_id` namiesto `slave`
- Všetky komentáre v kóde sú v angličtine (C#, Python, Arduino)

## Release a CI/CD

- GitHub Actions workflow: `.github/workflows/build-release.yml`
- Spustí sa automaticky pri push tagu `v*` (napr. `v1.0.0`)
- Builduje `AlarmMonitor.exe` cez PyInstaller na `windows-latest`
- Vytvorí GitHub Release s `AlarmMonitor.exe` a `config.json`

### Postup vydania novej verzie
```bash
git tag v1.x.x
git push origin v1.x.x
```

## GitHub Pages

- `index.html` v roote je publikovaný ako GitHub Pages
- URL: `https://orimslav.github.io/audio_converter/`
- Nastavenie: Settings → Pages → Branch: main / (root)

## Stav projektu

Projekt je funkčný (2026-03-29). Python aplikácia bola vytvorená spolu s Claude ako cross-platform alternatíva k pôvodnej C# aplikácii.

Posledné zmeny:
- pridaný `alarm_text` do Python konfigurácie (Settings dialog + config.json)
- preložené všetky komentáre v kóde do angličtiny (C#, Python, Arduino)
- opravená IP adresa vo firmware (10.10.10.10)
- opravené ukladanie config.json vo frozen exe (`sys.frozen` detekcia)
- pripravené README.md, README.sk.md, .gitignore
- GitHub Actions workflow pre automatický build exe pri tagu
- GitHub Pages pre index.html
