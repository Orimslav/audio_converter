# AudioConverter – Audio Alarm Monitor

Systém na detekciu audio signálu na PC a spustenie vizuálneho a zvukového alarmu cez sieť.

## Ako to funguje

```
Audio signál (jack kábel)
      ↓
[ESP32-S3 ADC pin IO17]  ← 100nF kondenzátor + delič 10k/10k
      ↓
[Detekcia audio – amplitúdová analýza, 300 vzoriek]
      ↓
[Modbus TCP Server – 10.10.10.10:502]
   └─ Coil 3: bool (0 = OK, 1 = ALARM)
      ↓
[Modbus TCP Klient – C# alebo Python]
      ↓
[AlarmStateMachine]
   ├─ AlarmActivated  → popup + zvuk v slučke
   ├─ AlarmMuted      → popup bez zvuku
   └─ AlarmCleared    → popup zatvorený
```

## Komponenty

### 1. ESP32-S3 Firmware (Arduino)
Beží na doske **Waveshare ESP32-S3-ETH** s W5500 Ethernetom.
Číta amplitúdu audio signálu z ADC pinu IO17 a vystavuje stav alarmu ako Modbus TCP coil 3.

Pozri [`20251216_audio_modbus_esp32s3_ModbusTCPSlave/`](20251216_audio_modbus_esp32s3_ModbusTCPSlave/)

### 2. C# WinForms aplikácia (Windows)
Natívna Windows tray aplikácia.

Pozri [`AlarmMonitor/`](AlarmMonitor/)

**Závislosti:** .NET 8.0, NModbus 3.0.81

### 3. Python Tkinter aplikácia (cross-platform)
Cross-platform alternatíva k C# aplikácii s identickým správaním.
Konfigurácia je uložená v `config.json` a editovateľná cez Settings dialóg.

Pozri [`alarm_monitor/`](alarm_monitor/)

**Závislosti:** Python 3.10+, pymodbus, pygame, pystray, Pillow

## Konfigurácia

| Parameter      | Hodnota      |
|----------------|--------------|
| Modbus IP      | 10.10.10.10  |
| Modbus Port    | 502          |
| Coil adresa    | 3            |
| Poll interval  | 150 ms       |
| Unit ID        | 1            |

## Stavový automat alarmu

```
[IDLE]
  ↓  Coil 3 = 1 (trvá > 100 ms)
[ACTIVE, NOT MUTED]   → popup + zvuk v slučke
  ↓  🔇 / Enter
[ACTIVE, MUTED]       → popup bez zvuku
  ↓  Coil 3 = 0 (trvá > 500 ms) → 3 s clear delay
[IDLE]                → popup zatvorený
```

## Hardvér – ESP32-S3

| Parameter      | Hodnota                   |
|----------------|---------------------------|
| Doska          | Waveshare ESP32-S3-ETH    |
| Ethernet       | W5500 cez SPI (GPIO 9–14) |
| ADC vstup      | IO17, 13-bit (0–8191)     |
| AMP_ON         | 300                       |
| AMP_OFF        | 80                        |
| DETECTION_TIME | 100 ms                    |
| RESET_TIME     | 500 ms                    |
| NUM_SAMPLES    | 300                       |

## Stiahnutie

Predkompilovaný exe je dostupný na stránke [Releases](https://github.com/Orimslav/audio_converter/releases).

Rozbaľ a spusti `AlarmMonitor.exe`. `config.json` musí byť v rovnakom priečinku — pri prvom spustení sa vytvorí automaticky.

## Vydanie novej verzie

GitHub Actions automaticky zbuilduje exe keď pushneš tag:

```bash
git tag v1.x.x
git push origin v1.x.x
```

## Štruktúra repozitára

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
│   └── build-release.yml        # CI: build exe pri tagu v*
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
