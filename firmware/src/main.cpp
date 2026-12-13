/**
 * ESP32-CAM Smart Agricultural Sensor & Edge Camera Node
 * Project: Post-Harvest Spoilage Prediction & Sell-First Advisor
 *
 * Finalized Hardware Pinout (Default env: esp32cam_usb_serial — Single-Batch USB Serial):
 * - I2C Bus (BMP280 Temp + Barometric Pressure, 3.3V): SDA on GPIO 13, SCL on GPIO 14
 * - Analog VOC Gas Sensor (MQ-135 AO via 10k + 10k 5V->2.5V divider): GPIO 15 (ADC2_CH3)
 * - Load Cell (1x HX711, Batch B1):
 *     Clock (SCK): GPIO 12
 *     Data Out (DT): GPIO 16
 * - UART0 USB Serial Bridge (via ESP32-CAM-MB): GPIO 1 (U0TXD), GPIO 3 (U0RXD)
 * - Camera (OV2640): Standard AI-Thinker DVP Pinout
 * - IMPORTANT: Keep microSD card slot EMPTY (shares GPIO 12, 13, 14, 15).
 *
 * Optional Legacy/Multi-Batch Wi-Fi Mode (env: esp32cam, without TRANSPORT_USB_SERIAL):
 * - Adds Load Cell B2 on GPIO 1 and B3 on GPIO 3 (shared SCK on GPIO 12)
 * - Note: On ESP32, ADC2 (GPIO 15) cannot be read while Wi-Fi is active; use an I2C ADC
 *   (e.g. ADS1115) for MQ-135 if deploying in Wi-Fi/MQTT mode.
 * - MQTT: Publishes telemetry & weights to Mosquitto broker
 * - HTTP: Uploads wide composite JPEG frames to /upload/composite
 */

#include <Arduino.h>
#include <Wire.h>
#include <ArduinoJson.h>
#define sensor_t camera_sensor_t
#include "esp_camera.h"
#undef sensor_t
#include <Adafruit_Sensor.h>
#include <Adafruit_BMP280.h>
#include "HX711.h"

#ifdef TRANSPORT_USB_SERIAL
#include "mbedtls/base64.h"
#else
#include <WiFi.h>
#include <PubSubClient.h>
#include <HTTPClient.h>
#endif

// --- Wi-Fi & Server Credentials ---
const char* WIFI_SSID     = "Your_WiFi_SSID";
const char* WIFI_PASS     = "Your_WiFi_Password";
const char* MQTT_SERVER   = "192.168.1.100";  // Laptop IP running Mosquitto
const int   MQTT_PORT     = 1883;
const char* SERVER_UPLOAD = "http://192.168.1.100:8000/upload/composite";

// --- Pin Allocations ---
#define I2C_SDA_PIN       13
#define I2C_SCL_PIN       14
#define MQ135_ADC_PIN     15

#define HX711_SHARED_SCK  12
#define HX711_DOUT_B1     16
#define HX711_DOUT_B2     1
#define HX711_DOUT_B3     3

// --- MQ-135 Electrical & Divider Constants ---
// 10 kOhm (top, AO -> GPIO 15) + 10 kOhm (bottom, GPIO 15 -> GND) => V_ao = 2.0 * V_adc
const float MQ135_DIVIDER_RATIO = 2.0f;
const float MQ135_VCC_V         = 5.0f;
const float MQ135_RL_OHM        = 2000.0f;   // Onboard RL SMD resistor marked "202" (2 kOhm)
const int   MQ135_SAMPLES       = 16;

// AI-Thinker ESP32-CAM Pin Definitions
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

// --- Peripherals ---
#ifndef TRANSPORT_USB_SERIAL
WiFiClient espClient;
PubSubClient mqttClient(espClient);
#endif
Adafruit_BMP280 bmp(&Wire);
bool bmpReady = false;
bool hx711Tared = false;
unsigned long lastBmpRetryTime = 0;

HX711 scaleB1;
#ifndef TRANSPORT_USB_SERIAL
HX711 scaleB2;
HX711 scaleB3;
#endif

// Calibration factors (Counts per gram - starting estimate for 10 kg cell; calibrate via test weights)
float CALIBRATION_B1 = 210.0;
float CALIBRATION_B2 = 420.0;
float CALIBRATION_B3 = 420.0;

// Timing counters
unsigned long lastTelemetryTime = 0;
#ifdef TRANSPORT_USB_SERIAL
const unsigned long TELEMETRY_INTERVAL_MS = 1000;   // 1 Hz live serial telemetry
const unsigned long IMAGE_INTERVAL_MS     = 15000;  // 15s serial JPEG snapshot (or CAPTURE cmd)
#else
const unsigned long TELEMETRY_INTERVAL_MS = 60000;  // 1 minute
const unsigned long IMAGE_INTERVAL_MS     = 3600000;    // 1 hour (or triggered)
#endif
unsigned long lastImageTime = 0;

// --- Function Declarations ---
void initCamera();
void initSensors();
bool tryInitBmp280(bool verboseScan);
float readMq135ResistanceOhm();
void connectWiFi();
void reconnectMQTT();
void publishAmbientTelemetry();
void publishBatchWeights();
void captureAndUploadFrame();

void setup() {
    // Note: Serial is available before re-purposing GPIO 1 and 3 in Wi-Fi multi-batch mode
    Serial.begin(115200);
    delay(1000);
    Serial.println("\n[NODE] Booting Smart Post-Harvest Node (ESP32-CAM + BMP280 + MQ-135 + HX711)...");

#ifndef TRANSPORT_USB_SERIAL
    connectWiFi();
    mqttClient.setServer(MQTT_SERVER, MQTT_PORT);
#endif
    initCamera();
    initSensors();
}

void loop() {
#ifdef TRANSPORT_USB_SERIAL
    // Handle on-demand commands from Python serial bridge or Serial Monitor
    if (Serial.available()) {
        String cmd = Serial.readStringUntil('\n');
        cmd.trim();
        if (cmd.equalsIgnoreCase("CAPTURE")) {
            captureAndUploadFrame();
        } else if (cmd.equalsIgnoreCase("TARE")) {
            if (scaleB1.wait_ready_timeout(1000)) {
                scaleB1.tare();
                Serial.println("[HX711] Tare complete.");
            } else {
                Serial.println("[HX711] Not detected; tare skipped.");
            }
        }
    }

    unsigned long now = millis();
    if (!bmpReady && (now - lastBmpRetryTime >= 2000)) {
        lastBmpRetryTime = now;
        tryInitBmp280(true);
    }
    if (!hx711Tared && scaleB1.is_ready()) {
        scaleB1.tare();
        hx711Tared = true;
        Serial.println("[HX711] Load cell B1 detected & auto-tared.");
    }
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryTime = now;
        publishAmbientTelemetry();
    }
    if (now - lastImageTime >= IMAGE_INTERVAL_MS) {
        lastImageTime = now;
        captureAndUploadFrame();
    }
    delay(50);
#else
    if (WiFi.status() != WL_CONNECTED) {
        connectWiFi();
    }

    if (!mqttClient.connected()) {
        reconnectMQTT();
    }
    mqttClient.loop();

    unsigned long now = millis();

    // 1. Periodically publish telemetry & weights (Default: every 60s)
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryTime = now;
        publishAmbientTelemetry();
        publishBatchWeights();
    }

    // 2. Periodically upload overhead camera snapshot (Default: hourly)
    if (now - lastImageTime >= IMAGE_INTERVAL_MS) {
        lastImageTime = now;
        captureAndUploadFrame();
    }

    delay(100);
#endif
}

// --- Subsystem Initializations ---

void initCamera() {
    camera_config_t config = {};
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer   = LEDC_TIMER_0;
    config.pin_d0       = Y2_GPIO_NUM;
    config.pin_d1       = Y3_GPIO_NUM;
    config.pin_d2       = Y4_GPIO_NUM;
    config.pin_d3       = Y5_GPIO_NUM;
    config.pin_d4       = Y6_GPIO_NUM;
    config.pin_d5       = Y7_GPIO_NUM;
    config.pin_d6       = Y8_GPIO_NUM;
    config.pin_d7       = Y9_GPIO_NUM;
    config.pin_xclk     = XCLK_GPIO_NUM;
    config.pin_pclk     = PCLK_GPIO_NUM;
    config.pin_vsync    = VSYNC_GPIO_NUM;
    config.pin_href     = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn     = PWDN_GPIO_NUM;
    config.pin_reset    = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.grab_mode    = CAMERA_GRAB_WHEN_EMPTY;
    config.fb_location  = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;

    // Use SVGA (800x600) or UXGA (1600x1200) depending on PSRAM & transport
#ifdef TRANSPORT_USB_SERIAL
    config.frame_size   = FRAMESIZE_SVGA;
    config.jpeg_quality = 14;
    config.fb_count     = 1;
#else
    if (psramFound()) {
        config.frame_size   = FRAMESIZE_UXGA;
        config.jpeg_quality = 10;
        config.fb_count     = 2;
    } else {
        config.frame_size   = FRAMESIZE_SVGA;
        config.jpeg_quality = 12;
        config.fb_count     = 1;
    }
#endif

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("[CAM] Camera init failed with error 0x%x\n", err);
    } else {
        Serial.println("[CAM] Camera initialized successfully.");
    }
}

bool tryInitBmp280(bool verboseScan) {
    // Support standard BMP280 (0x58) and compatible BME280 (0x60) at 0x76 / 0x77
    const uint8_t addrs[2] = {0x76, 0x77};
    const uint8_t ids[2]   = {0x58, 0x60};
    for (int a = 0; a < 2; a++) {
        for (int c = 0; c < 2; c++) {
            if (bmp.begin(addrs[a], ids[c])) {
                bmpReady = true;
                bmp.setSampling(
                    Adafruit_BMP280::MODE_NORMAL,
                    Adafruit_BMP280::SAMPLING_X2,
                    Adafruit_BMP280::SAMPLING_X16,
                    Adafruit_BMP280::FILTER_X16,
                    Adafruit_BMP280::STANDBY_MS_500
                );
                Serial.printf("[BMP280] Found at I2C 0x%02X (chipID=0x%02X).\n", addrs[a], ids[c]);
                return true;
            }
        }
    }

    bmpReady = false;
    if (verboseScan) {
        int sdaLvl = digitalRead(I2C_SDA_PIN);
        int sclLvl = digitalRead(I2C_SCL_PIN);
        int found = 0;
        Serial.printf("[I2C-SCAN] SDA(%d)=%d SCL(%d)=%d | devices:", I2C_SDA_PIN, sdaLvl, I2C_SCL_PIN, sclLvl);
        for (uint8_t addr = 0x08; addr <= 0x77; addr++) {
            Wire.beginTransmission(addr);
            if (Wire.endTransmission() == 0) {
                found++;
                Wire.beginTransmission(addr);
                Wire.write(0xD0);
                uint8_t chipId = 0;
                if (Wire.endTransmission(false) == 0 && Wire.requestFrom((uint8_t)addr, (uint8_t)1) == 1) {
                    chipId = Wire.read();
                }
                Serial.printf(" 0x%02X(id=0x%02X)", addr, chipId);
            }
        }
        if (found == 0) {
            Serial.print(" NONE");
        }
        Serial.println();
    }
    return false;
}

void initSensors() {
    // 1. Initialize I2C bus on GPIO 13 (SDA) and GPIO 14 (SCL)
    Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);

    // 2. Initialize BMP280 (try 0x76 then 0x77)
    if (!tryInitBmp280(true)) {
        Serial.println("[BMP280] Could not find BMP280 sensor at 0x76 or 0x77! Check SDA(13)/SCL(14)/CSB(3.3V).");
    }

    // 3. Initialize MQ-135 Analog ADC (GPIO 15 via 10k+10k divider)
    analogReadResolution(12);
    analogSetPinAttenuation(MQ135_ADC_PIN, ADC_11db);
    uint32_t bootMv = analogReadMilliVolts(MQ135_ADC_PIN);
    Serial.printf("[MQ135] ADC GPIO %d initialized (boot divider read: %u mV, Rs=%.0f Ohm).\n",
                  MQ135_ADC_PIN, bootMv, readMq135ResistanceOhm());

    // 4. Initialize Load Cell(s) without blocking boot if disconnected
    scaleB1.begin(HX711_DOUT_B1, HX711_SHARED_SCK);
    scaleB1.set_scale(CALIBRATION_B1);

#ifdef TRANSPORT_USB_SERIAL
    if (scaleB1.wait_ready_timeout(1000)) {
        scaleB1.tare();
        hx711Tared = true;
        Serial.println("[HX711] Single-batch load cell B1 initialized & tared.");
    } else {
        Serial.println("[HX711] Load cell B1 not detected at boot (will auto-tare once connected).");
    }
#else
    scaleB1.tare();
    scaleB2.begin(HX711_DOUT_B2, HX711_SHARED_SCK);
    scaleB2.set_scale(CALIBRATION_B2);
    scaleB2.tare();

    scaleB3.begin(HX711_DOUT_B3, HX711_SHARED_SCK);
    scaleB3.set_scale(CALIBRATION_B3);
    scaleB3.tare();

    Serial.println("[HX711] 3-Batch Load Cells initialized.");
#endif
}

float readMq135ResistanceOhm() {
    uint32_t sumMv = 0;
    for (int i = 0; i < MQ135_SAMPLES; i++) {
        sumMv += analogReadMilliVolts(MQ135_ADC_PIN);
        delay(2);
    }
    float avgAdcV = (sumMv / (float)MQ135_SAMPLES) / 1000.0f;
    float vAo = avgAdcV * MQ135_DIVIDER_RATIO;
    // Clamp V_ao away from 0V / Vcc rails to avoid division by zero or negative Rs
    if (vAo < 0.05f) vAo = 0.05f;
    if (vAo > 4.95f) vAo = 4.95f;
    float rsOhm = MQ135_RL_OHM * ((MQ135_VCC_V - vAo) / vAo);
    if (rsOhm < 100.0f) rsOhm = 100.0f;
    return rsOhm;
}

#ifndef TRANSPORT_USB_SERIAL

void connectWiFi() {
    if (WiFi.status() == WL_CONNECTED) return;

    Serial.printf("[WIFI] Connecting to %s...\n", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 20) {
        delay(500);
        Serial.print(".");
        attempts++;
    }

    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("\n[WIFI] Connected! IP: %s\n", WiFi.localIP().toString().c_str());
    } else {
        Serial.println("\n[WIFI] Connection failed. Will retry.");
    }
}

void reconnectMQTT() {
    int attempts = 0;
    while (!mqttClient.connected() && attempts < 3) {
        Serial.print("[MQTT] Connecting to broker...");
        if (mqttClient.connect("ESP32CAM_PostHarvest_Node")) {
            Serial.println(" Connected!");
        } else {
            Serial.printf(" Failed (rc=%d). Retrying...\n", mqttClient.state());
            delay(1000);
            attempts++;
        }
    }
}
#endif

// --- Data Transmission Routines ---

void publishAmbientTelemetry() {
    if (!bmpReady) {
#ifdef TRANSPORT_USB_SERIAL
        float gasResOhm = readMq135ResistanceOhm();
        float weight = scaleB1.is_ready() ? scaleB1.get_units(5) : 0.0;
        Serial.printf("[BMP280] Sensor not initialized; skipping JSON telemetry. (MQ135 Rs=%.0f Ohm, HX711=%.1f g)\n",
                      gasResOhm, weight);
#else
        Serial.println("[BMP280] Sensor not initialized; skipping telemetry packet.");
#endif
        return;
    }

    float tempC = bmp.readTemperature();
    float pressureHpa = bmp.readPressure() / 100.0f;
    if (isnan(tempC) || isnan(pressureHpa)) {
        Serial.println("[BMP280] Failed to read valid temperature/pressure.");
        return;
    }

    float gasResOhm = readMq135ResistanceOhm();

#ifdef TRANSPORT_USB_SERIAL
    float weight = scaleB1.is_ready() ? scaleB1.get_units(5) : 0.0;
    if (weight < 0) weight = 0.0;

    StaticJsonDocument<256> doc;
    doc["type"]         = "telemetry";
    doc["temp_c"]       = round(tempC * 100.0) / 100.0;
    doc["pressure_hpa"] = round(pressureHpa * 10.0) / 10.0;
    doc["gas_res_ohm"]  = (long)round(gasResOhm);
    doc["weight_g"]     = round(weight * 10.0) / 10.0;

    serializeJson(doc, Serial);
    Serial.println();
#else
    StaticJsonDocument<256> doc;
    // Format timestamp or leave ISO generation to server
    doc["ts"]           = "2026-10-05T10:30:00Z";
    doc["temp_c"]       = round(tempC * 100.0) / 100.0;
    doc["pressure_hpa"] = round(pressureHpa * 10.0) / 10.0;
    doc["gas_res_ohm"]  = (long)round(gasResOhm);

    char buffer[256];
    serializeJson(doc, buffer);
    mqttClient.publish("spoilage/ambient/telemetry", buffer);
    Serial.printf("[MQTT -> Ambient]: %s\n", buffer);
#endif
}

#ifndef TRANSPORT_USB_SERIAL
void publishBatchWeight(const char* batchId, HX711& scale) {
    float weight = scale.is_ready() ? scale.get_units(5) : 0.0;
    if (weight < 0) weight = 0.0;

    StaticJsonDocument<150> doc;
    doc["batch_id"] = batchId;
    doc["ts"]       = "2026-10-05T10:30:00Z";
    doc["weight_g"] = round(weight * 10.0) / 10.0;

    char topic[64];
    snprintf(topic, sizeof(topic), "spoilage/%s/weight", batchId);

    char buffer[200];
    serializeJson(doc, buffer);
    mqttClient.publish(topic, buffer);
    Serial.printf("[MQTT -> %s]: %s\n", topic, buffer);
}

void publishBatchWeights() {
    publishBatchWeight("B1", scaleB1);
    publishBatchWeight("B2", scaleB2);
    publishBatchWeight("B3", scaleB3);
}
#endif

void captureAndUploadFrame() {
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
        Serial.println("[CAM] Camera capture failed!");
        return;
    }

#ifdef TRANSPORT_USB_SERIAL
    size_t b64MaxLen = ((fb->len + 2) / 3) * 4 + 4;
    uint8_t* b64Buf = (uint8_t*)malloc(b64MaxLen);
    if (b64Buf) {
        size_t outLen = 0;
        if (mbedtls_base64_encode(b64Buf, b64MaxLen, &outLen, fb->buf, fb->len) == 0) {
            b64Buf[outLen] = '\0';
            Serial.print("{\"type\":\"image\",\"encoding\":\"base64\",\"format\":\"jpeg\",\"data\":\"");
            Serial.print((const char*)b64Buf);
            Serial.println("\"}");
        }
        free(b64Buf);
    }
#else
    Serial.println("[CAM] Capturing composite frame...");
    if (WiFi.status() == WL_CONNECTED) {
        HTTPClient http;
        http.begin(SERVER_UPLOAD);

        String boundary = "----ESP32Boundary7MA4YWxkTrZu0gW";
        http.addHeader("Content-Type", "multipart/form-data; boundary=" + boundary);

        String head = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"image\"; filename=\"composite.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n";
        String tail = "\r\n--" + boundary + "--\r\n";

        size_t totalLen = head.length() + fb->len + tail.length();
        uint8_t* payload = (uint8_t*)malloc(totalLen);

        if (payload) {
            memcpy(payload, head.c_str(), head.length());
            memcpy(payload + head.length(), fb->buf, fb->len);
            memcpy(payload + head.length() + fb->len, tail.c_str(), tail.length());

            int httpResponseCode = http.POST(payload, totalLen);
            Serial.printf("[HTTP -> Upload]: Response code %d\n", httpResponseCode);
            free(payload);
        }
        http.end();
    }
#endif

    esp_camera_fb_return(fb);
}
