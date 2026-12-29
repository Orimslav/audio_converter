/*
 * Audio Signal Detector - Modbus TCP Server
 * Waveshare ESP32-S3-ETH with W5500 Ethernet
 *
 * Detects audio signal from PC via jack cable and exposes
 * alarm state via Modbus TCP (coil 3)
 *
 * Hardware:
 * - Waveshare ESP32-S3-ETH
 * - W5500 Ethernet (via SPI)
 * - Audio jack signal -> 100nF capacitor in series (blocks DC) -> IO17 (ADC)
 * - Bias for IO17: 10k to 3.3V and 10k to GND (about 1.65V)
 * - USB-C power supply
 *
 * Network settings:
 * - IP: 10.10.10.10
 * - Mask: 255.255.255.0
 * - Gateway: 10.10.10.254
 * - Modbus Port: 502
 * - Coil: 3
 */

#include <SPI.h>
#include <Ethernet.h>
#include <ModbusTCPSlave.h>

// ===== CONFIGURATION =====

// W5500 SPI pins (Waveshare ESP32-S3-ETH)
#define ETH_RST_PIN   9
#define ETH_INT_PIN   10
#define ETH_MOSI_PIN  11
#define ETH_MISO_PIN  12
#define ETH_SCK_PIN   13
#define ETH_CS_PIN    14

// Network settings
byte mac[] = { 0xDE, 0xAD, 0xBE, 0xEF, 0xFE, 0xED };
IPAddress local_IP(10, 10, 10, 10);
IPAddress gateway(10, 10, 10, 254);
IPAddress subnet(255, 255, 255, 0);

// Modbus settings
#define MODBUS_PORT   502
#define COIL_ADDRESS  3
#define NUM_COILS     10   // Total coil count (0-9)

// Audio detection
#define AUDIO_PIN       17          // IO17 - ADC pin on ESP32-S3

// Number of samples for amplitude calculation
const int NUM_SAMPLES = 300;

// Amplitude thresholds
// silence: amp ~15-40, alarm: amp ~900+
const int AMP_ON  = 300;   // above this value = alarm
const int AMP_OFF = 80;    // below this value = silence (hysteresis)

// Timing filters
const unsigned long DETECTION_TIME = 100;   // ms – how long amp must be > AMP_ON
const unsigned long RESET_TIME     = 500;   // ms – how long amp must be < AMP_OFF

// ===== GLOBAL VARIABLES =====

EthernetServer ethServer(MODBUS_PORT);
ModbusTCPSlave modbus;

// Modbus registers
bool coils[NUM_COILS];

bool audioDetected = false;          // currently in high-amplitude state
unsigned long detectionStartTime = 0;
unsigned long lastHighAmpTime   = 0;
unsigned long lastLowAmpTime    = 0;

bool coilState = false;             // current alarm state (coil 3)

// ===== FUNCTIONS =====

// Update alarm state based on measured amplitude
void updateAlarmFromAmplitude(int amplitude) {
  static unsigned long highStart = 0;  // when we went above AMP_ON
  static unsigned long lowStart  = 0;  // when we went below AMP_OFF

  unsigned long now = millis();

  // ----- ALARM ON -----
  if (amplitude > AMP_ON) {

    // just crossed AMP_ON and timing not yet started
    if (highStart == 0) {
      highStart = now;

      // debug message only when alarm is not yet active
      if (!coilState) {
        Serial.println("\n>>> DETECTION: high amplitude, waiting for ALARM confirmation...");
      }
    }

    // above threshold – reset OFF timer
    lowStart = 0;

    // alarm not yet ON and amplitude has been above threshold long enough
    if (!coilState && (now - highStart >= DETECTION_TIME)) {
      coilState = true;
      coils[COIL_ADDRESS] = true;
      Serial.println(">>> Modbus Coil 3 = 1 (ALARM ACTIVE) <<<");
    }
  }


  // ----- ALARM OFF -----
  else if (amplitude < AMP_OFF) {
    if (lowStart == 0) {
      lowStart = now;           // just dropped below AMP_OFF
    }

    highStart = 0;              // reset ON timer

    if (coilState && (now - lowStart >= RESET_TIME)) {
      coilState = false;
      coils[COIL_ADDRESS] = false;
      Serial.println(">>> Modbus Coil 3 = 0 (ALARM INACTIVE) <<<");
    }
  }

  // ----- BETWEEN THRESHOLDS (hysteresis) -----
  else {
    // amplitude between AMP_OFF and AMP_ON – no state change,
    // reset both timers so ON/OFF timing starts fresh
    highStart = 0;
    lowStart  = 0;
  }
}


// ===== SETUP =====

void setup() {
  Serial.begin(115200);
  delay(2000);  // Wait for Serial Monitor to open

  Serial.println("\n=== Audio Signal Detector - Modbus TCP Server ===");
  Serial.println("Hardware: Waveshare ESP32-S3-ETH");
  Serial.println("Ethernet: W5500 (SPI)");
  Serial.println("Modbus Library: ModbusTCPSlave");
  Serial.println("Version: 4.0 (amplitude detection)");

  // Configure audio pin as analog input
  pinMode(AUDIO_PIN, INPUT);
  analogReadResolution(13);       // 12-bit ADC, scaled to 13 bits (0-8191)
  analogSetAttenuation(ADC_11db); // Range ~0-3.3V

  // Initialize Modbus coils
  for (int i = 0; i < NUM_COILS; i++) {
    coils[i] = false;
  }

  // Initialize SPI for W5500
  Serial.println("\nInitializing SPI and W5500 Ethernet...");

  // Reset W5500
  pinMode(ETH_RST_PIN, OUTPUT);
  digitalWrite(ETH_RST_PIN, LOW);
  delay(50);
  digitalWrite(ETH_RST_PIN, HIGH);
  delay(200);

  // Initialize SPI with custom pins
  SPI.begin(ETH_SCK_PIN, ETH_MISO_PIN, ETH_MOSI_PIN, ETH_CS_PIN);

  // Initialize Ethernet with W5500
  Ethernet.init(ETH_CS_PIN);

  // Configure static IP address
  Ethernet.begin(mac, local_IP, gateway, gateway, subnet);

  // Wait for link
  Serial.print("Waiting for Ethernet link");
  int timeout = 20;  // 10 seconds
  while (Ethernet.linkStatus() == LinkOFF && timeout > 0) {
    Serial.print(".");
    delay(500);
    timeout--;
  }
  Serial.println();

  if (Ethernet.linkStatus() == LinkON) {
    Serial.println("Ethernet connected!");
    Serial.print("IP address: ");
    Serial.println(Ethernet.localIP());
    Serial.print("Gateway: ");
    Serial.println(Ethernet.gatewayIP());
    Serial.print("Subnet mask: ");
    Serial.println(Ethernet.subnetMask());
  } else {
    Serial.println("ERROR: Ethernet failed to connect!");
    Serial.println("Check RJ45 cable and network settings.");
  }

  // Initialize Modbus TCP server
  Serial.println("\nInitializing Modbus TCP server...");

  // Configure Modbus coils
  modbus.configureCoils(coils, NUM_COILS);

  // Start Ethernet server
  ethServer.begin();

  Serial.print("Modbus TCP server running on port: ");
  Serial.println(MODBUS_PORT);
  Serial.print("Coil address for alarm: ");
  Serial.println(COIL_ADDRESS);
  Serial.print("Total coil count: ");
  Serial.println(NUM_COILS);

  Serial.println("\n=== SYSTEM READY ===");
  Serial.println("Waiting for audio signal...\n");
}

// ===== LOOP =====

void loop() {
  // Maintain Ethernet connection
  Ethernet.maintain();

  // Process Modbus requests
  EthernetClient client = ethServer.available();
  if (client.connected()) {
    modbus.poll(client);
  }

  // ====================================
  //   AUDIO SIGNAL AMPLITUDE MEASUREMENT
  // ====================================
  int minVal = 8191;
  int maxVal = 0;

  for (int i = 0; i < NUM_SAMPLES; i++) {
    int v = analogRead(AUDIO_PIN);
    if (v < minVal) minVal = v;
    if (v > maxVal) maxVal = v;
    delayMicroseconds(200);   // fast sampling
  }

  int amplitude = maxVal - minVal;

  // update alarm state
  updateAlarmFromAmplitude(amplitude);

  // Debug output (every 100ms)
  static unsigned long lastPrint = 0;
  if (millis() - lastPrint > 100) {
    Serial.print("min: ");
    Serial.print(minVal);
    Serial.print(" | max: ");
    Serial.print(maxVal);
    Serial.print(" | amp: ");
    Serial.print(amplitude);
    Serial.print(" | Link: ");
    Serial.print(Ethernet.linkStatus() == LinkON ? "UP" : "DOWN");
    Serial.print(" | Coil ");
    Serial.print(COIL_ADDRESS);
    Serial.print(": ");
    Serial.println(coilState ? "1 (ALARM)" : "0 (OK)");
    lastPrint = millis();
  }

  // small pause to avoid unnecessary CPU load
  delay(10);
}
