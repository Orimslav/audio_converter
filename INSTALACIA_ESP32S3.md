# Inštalačný návod - Waveshare ESP32-S3-ETH Audio Modbus TCP Detektor

## DÔLEŽITÉ: Tvoja doska
Máš **Waveshare ESP32-S3-ETH** s W5500 Ethernetom!
- **NIE** WT32-ETH01
- **ESP32-S3** (nie klasický ESP32)
- **W5500** cez SPI (nie LAN8720)

---

## 1. Inštalácia Arduino IDE

1. Stiahni Arduino IDE 2.x z: https://www.arduino.cc/en/software
2. Nainštaluj ho na svoj počítač

---

## 2. Pridanie ESP32 Board Manager

1. Otvor Arduino IDE
2. Choď do **File → Preferences** (alebo **Arduino IDE → Settings** na Mac)
3. V poli **Additional Board Manager URLs** pridaj:
   ```
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
4. Klikni **OK**
5. Choď do **Tools → Board → Boards Manager**
6. Vyhľadaj **"esp32"**
7. Nainštaluj **"esp32 by Espressif Systems"** verzia **3.3.4** alebo novšia ✅

---

## 3. Inštalácia potrebných knižníc

### A) Ethernet knižnica (pre W5500)

Projekt používa knižnicu **"Ethernet" by Arduino** (`Ethernet.h`). Nie je to `ETH.h` z ESP32 core.

1. Choď do **Tools → Manage Libraries**
2. Vyhľadaj **"Ethernet"**
3. Uisti sa, že je nainštalovaná **"Ethernet" by Arduino** (s Arduino IDE zvyčajne už je)

### B) Modbus TCP knižnica

1. Choď do **Tools → Manage Libraries** (Ctrl+Shift+I)
2. Vyhľadaj **"ModbusTCPSlave"**
3. Nainštaluj **"ModbusTCPSlave"** od C. M. Bulliner
4. Potvrď aj inštaláciu závislostí: **ModbusADU**, **ModbusTCPComm** a **ModbusSlaveLogic**

---

## 4. Výber správnej dosky (Board)

1. Pripoj ESP32-S3-ETH cez USB-C kábel
2. V Arduino IDE choď do **Tools → Board → esp32**
3. Vyber: **"ESP32S3 Dev Module"** ✅
4. Nastav **Port**: Vyber COM port kde je pripojený modul

---

## 5. Nastavenia pre ESP32-S3 pred nahratím

V **Tools** menu nastav:

- **Board**: ESP32S3 Dev Module ✅
- **USB CDC On Boot**: Enabled (DÔLEŽITÉ pre Serial Monitor!)
- **USB DFU On Boot**: Disabled
- **USB Firmware MSC On Boot**: Disabled
- **Upload Mode**: UART0 / Hardware CDC
- **Upload Speed**: 921600
- **CPU Frequency**: 240MHz
- **Flash Mode**: QIO 80MHz
- **Flash Size**: 16MB (alebo podľa tvojej dosky)
- **Partition Scheme**: Default 4MB with spiffs
- **PSRAM**: OPI PSRAM (ak máš 8MB PSRAM)
- **Core Debug Level**: None (alebo Info pre debugging)
- **Port**: [Tvoj COM port]

---

## 6. Nahraj kód

1. Otvor súbor **20251216_audio_modbus_esp32s3_ModbusTCPSlave.ino** v Arduino IDE
2. Klikni na **Verify** (✓) aby sa kód skompiloval
3. Ak je kompilácia OK, klikni na **Upload** (→)
4. **DÔLEŽITÉ**: Ak upload nefunguje, stlač a drž tlačidlo **BOOT** (GPIO0) na doske počas uploadu
5. Počkaj kým sa nahrá (zobrazí sa "Done uploading")

---

## 7. Testovanie

1. Otvor **Serial Monitor** (Tools → Serial Monitor)
2. Nastav Baud Rate na **115200**
3. Mal by si vidieť výpisy (skrátené):
   ```
   === Audio Signal Detector - Modbus TCP Server ===
   Hardware: Waveshare ESP32-S3-ETH
   ...
   Ethernet connected!
   IP address: 10.10.10.10
   ...
   Modbus TCP server running on port: 502
   Coil address for alarm: 3
   ...
   === SYSTEM READY ===
   Waiting for audio signal...

   min: 0 | max: 24 | amp: 24 | Link: UP | Coil 3: 0 (OK)
   ```

---

## 8. Ladenie citlivosti

Firmvér nemeria jednu hodnotu, ale **amplitúdu** (`amp`): rozdiel medzi najväčšou a najmenšou z 300 vzoriek.
V kóde sú dva prahy:
```cpp
const int AMP_ON  = 300;   // above this value = alarm
const int AMP_OFF = 80;    // below this value = silence (hysteresis)
```

- `amp` nad **AMP_ON** aspoň 100 ms → Coil 3 = 1
- `amp` pod **AMP_OFF** aspoň 500 ms → Coil 3 = 0
- medzi prahmi sa stav nemení (hysterézia)

**Ako nastaviť správne:**

1. V Serial Monitore sleduj hodnotu `amp` v tichu. Podľa komentára v kóde býva asi 15-40.
2. Prehraj pípnutie a sleduj `amp` znova. Podľa komentára v kóde býva asi 900 a viac.
3. **AMP_OFF** nastav bezpečne nad hodnotu v tichu.
4. **AMP_ON** nastav bezpečne pod hodnotu pri pípnutí a vždy vyššie ako AMP_OFF.
5. Po zmene nahraj kód znova.

Rozsah hodnôt je približne 0-8191. ADC v ESP32-S3 je 12-bitový, `analogReadResolution(13)` výsledok len prepočíta na 13-bitovú stupnicu.

---

## 9. Overenie Ethernetu

V Serial Monitore skontroluj:
```
Ethernet connected!
IP address: 10.10.10.10
Link: UP
```

Ak vidíš **Link: DOWN**:
- Skontroluj RJ45 kábel
- Skontroluj, či switch/router funguje
- Skúsi iný kábel

---

## 10. Testovanie Modbus pripojenia

### Windows - Modbus Poll
- Stiahni: https://www.modbustools.com/download.html
- Nastav:
  - Connection: Modbus TCP/IP
  - IP Address: 10.10.10.10
  - Port: 502
  - Unit ID: 1
  - Read: Coils
  - Address: 3

### Linux/Python
```bash
pip install "pymodbus>=3.10"

python3 -c "
from pymodbus.client import ModbusTcpClient
client = ModbusTcpClient('10.10.10.10', port=502)
client.connect()
result = client.read_coils(3, count=1, device_id=1)
print(f'Coil 3: {result.bits[0]}')
client.close()
"
```

---

## Riešenie problémov

### Kompilácia zlyhá
- Uisti sa, že máš nainštalovaný **esp32 by Espressif Systems verzia 3.3.4+**
- Skontroluj, či si vybral **ESP32S3 Dev Module** (nie ESP32 Dev Module!)
- Reštartuj Arduino IDE

### Upload sa nedarí
- Stlač a drž **BOOT** tlačidlo počas uploadu
- Skús iný USB kábel
- Skús nižšiu Upload Speed (115200)
- Uisti sa, že si vybral správny COM port

### Serial Monitor je prázdny
- Uisti sa, že máš nastavené **USB CDC On Boot: Enabled**
- Klikni na **RESET** tlačidlo na doske
- Reštartuj Serial Monitor

### Ethernet sa nepripojí (Link: DOWN)
- Skontroluj RJ45 kábel
- Skúsi priamy kábel do routera (nie cez switch)
- Skontroluj, či LED na RJ45 konektore svieti
- W5500 potrebuje čas na inicializáciu - počkaj 5-10 sekúnd

### Nízke audio hodnoty
- Skontroluj zapojenie: signál z jacku ide cez kondenzátor 100nF v sérii na **IO17**, z IO17 vedie jeden rezistor 10k na 3.3V a druhý 10k na GND
- Skontroluj, či je jack kábel správne pripojený na **IO17**
- Zvýš hlasitosť PC
- Ak je `amp` pri pípnutí stále pod 300, zníž AMP_ON (musí ostať vyššie ako AMP_OFF)

### Vysoké audio hodnoty aj bez signálu
- Skontroluj GND pripojenie
- Ak je `amp` v tichu stále nad 80, je tam šum - zvýš AMP_OFF, prípadne aj AMP_ON
- Skontroluj kvalitu kondenzátora 100nF

---

## Špecifiká Waveshare ESP32-S3-ETH

### W5500 SPI piny (už nakonfigurované v kóde):
- GPIO9: RST
- GPIO10: INT
- GPIO11: MOSI
- GPIO12: MISO
- GPIO13: SCK
- GPIO14: CS

### ADC piny na ESP32-S3:
- IO1-IO10 sú ADC1
- IO11-IO20 sú ADC2
- **IO17 je ADC2_CH6** - používame tento!

### USB CDC:
- ESP32-S3 používa native USB
- **MUSÍŠ** mať nastavené "USB CDC On Boot: Enabled"
- Bez toho Serial Monitor nebude fungovať!

---

## Poznámky

- Coil 3 = 1 keď je detekovaný audio signál
- Coil 3 = 0 keď signál nie je prítomný
- Signál musí trvať minimálne 100ms (nastaviteľné)
- Po skončení signálu sa coil resetuje po 500ms (nastaviteľné)
- W5500 podporuje iba 10/100Mbps (nie Gigabit)
- PoE modul je voliteľný - ak ho nemáš, použi USB-C napájanie
