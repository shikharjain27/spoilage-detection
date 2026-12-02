# ESP32-CAM Wiring, Flashing & Calibration Guide

This guide covers assembling, wiring, flashing, and calibrating the **finalized single-node USB Serial hardware rig** (`esp32cam_usb_serial`: `1× ESP32-CAM`, `1× BME680`, `1× 5 kg Load Cell + HX711`, and `1× USB-to-TTL adapter`).

---

## 1. Pre-Assembly Soldering & Mechanical Mounting

### 1.1 Soldering (Required Only on Two Modules)
- **5 kg Load Cell (YZC-131) → HX711 Board (4 wires):** Solder the 4 load-cell leads onto the HX711 PCB pads:
  - `Red` → `E+`
  - `Black` → `E-`
  - `White` → `A-`
  - `Green` → `A+`
- **Pin Headers (if shipped unsoldered):** Solder the 2.54 mm male header strips onto the `BME680` (`VIN`, `GND`, `SCL`, `SDA`) and `HX711` (`VCC`, `GND`, `DT`, `SCK`). *(Skip if you bought pre-soldered breakouts or had a local repair shop solder them.)*

### 1.2 Load Cell Mounting (M4 Hardware)
A strain-gauge load cell must bend slightly under load to measure weight:
1. Mount the **fixed end** (arrow pointing down on the load end, opposite end fixed) onto a rigid cardboard/wood baseboard using **M4 screws + washers/spacers** so the bar sits off the board.
2. Mount a small matte-white plastic plate or stiff cardboard tray on the **load end** using **M4 screws + spacers** so the tray touches **only** the load end of the bar.

---

## 2. Pin Assignment & Connection Blueprint (Finalized Single-Batch Rig)

Use the 400-pin breadboard to distribute the shared `3.3V`, `5V`, and `GND` rails cleanly with DuPont jumper wires:

| Component | Component Pin | ESP32-CAM / Rail | Notes |
|---|---|---|---|
| **USB-to-TTL** | `5V / VCC` | ESP32-CAM `5V` (via breadboard rail) | Powers ESP32-CAM from laptop USB (or use external 5V 2A adapter) |
| **USB-to-TTL** | `GND` | Common `GND` rail | Shared across ESP32-CAM, BME680, HX711 |
| **USB-to-TTL** | `TXD` | **GPIO 3 (U0RXD)** | Stays connected during runtime for `tools/serial_bridge.py` |
| **USB-to-TTL** | `RXD` | **GPIO 1 (U0TXD)** | Stays connected during runtime for `tools/serial_bridge.py` |
| **BME680** | `VIN` | `3.3V` (from ESP32-CAM `3V3` pin) | Runs on 3.3V |
| **BME680** | `GND` | Common `GND` rail | Common ground |
| **BME680** | `SDA` | **GPIO 13** | I2C Data (add 4.7 kΩ pull-up to 3.3V if breakout lacks onboard pull-ups) |
| **BME680** | `SCL` | **GPIO 14** | I2C Clock (add 4.7 kΩ pull-up to 3.3V if breakout lacks onboard pull-ups) |
| **HX711 (B1)** | `VCC` | `3.3V` (or `5V` rail) | `3.3V` keeps `DT` logic at 3.3V safe for ESP32 |
| **HX711 (B1)** | `GND` | Common `GND` rail | Common ground |
| **HX711 (B1)** | `SCK` | **GPIO 12** | Clock line |
| **HX711 (B1)** | `DT` | **GPIO 16** | Data line (zero conflict with UART0) |

> **Lighting & Background:** Place a reused desk lamp evenly above the tray and use a matte-white tray surface or A4 sheet under the banana bunch (expected by `LightingNormalizer`).

---

## 3. USB-to-TTL Flashing Procedure

Since the AI-Thinker ESP32-CAM lacks an onboard USB-to-UART chip, flash it through the USB-to-TTL adapter (`FTDI` / `CP2102` / `CH340`):

```
[USB-to-TTL Adapter]                  [ESP32-CAM]
       VCC (5V) -------------------------> 5V
       GND ------------------------------> GND
       TXD ------------------------------> U0RXD (GPIO 3)
       RXD ------------------------------> U0TXD (GPIO 1)

       [Flashing Jumper]:
       GPIO 0 ---------------------------> GND (Connect ONLY during flashing)
```

### Flashing Steps:
1. **Enter Bootloader Mode:** Connect `GPIO 0` to `GND` with a DuPont jumper wire.
2. **Plug into Laptop:** Connect the USB-to-TTL adapter to your laptop via a USB data cable.
3. **Flash Default Firmware (`esp32cam_usb_serial`):**
   - With PlatformIO (`default_envs = esp32cam_usb_serial` in `firmware/platformio.ini`):
     ```bash
     cd firmware
     pio run -e esp32cam_usb_serial -t upload
     ```
   - Or in Arduino IDE: select **"AI Thinker ESP32-CAM"**, add `-DTRANSPORT_USB_SERIAL`, set upload speed to `115200` or `921600`, and click **Upload**.
4. **Boot into Runtime Mode:**
   - **Disconnect `GPIO 0` from `GND`.**
   - Press the tiny **RST / RESET** button on the back of the ESP32-CAM.
   - Leave the USB-to-TTL adapter plugged in and start the Python serial bridge on your laptop:
     ```bash
     python -m tools.serial_bridge --server http://127.0.0.1:8000
     ```
   - Open `http://127.0.0.1:8000/demo/hardware` to watch live telemetry, load-cell weight, and camera snapshots.

---

## 4. Load Cell Tare & Weight Calibration

Each load cell + HX711 combination produces raw ADC counts that must be converted to grams:

1. **Tare:** Start with an empty tray; `scaleB1.tare()` sets the zero-gram baseline on boot.
2. **Calibration Factor:** Place a known test weight (e.g., a 200 g object or smartphone):
   $$\text{Calibration Factor} = \frac{\text{Raw ADC Counts}}{\text{Known Weight in Grams}}$$
3. Update `CALIBRATION_B1` in `firmware/src/main.cpp` (typical values: `400.0`–`440.0` counts/gram) and re-upload.

---

## 5. Wokwi Simulation Testing (Without Physical Hardware)

You can verify the single-node firmware wiring in the free online Wokwi simulator (`firmware/diagram.json` already models `1× ESP32-CAM`, `1× BME680` on GPIO 13/14, and `1× HX711` on GPIO 16/12):
1. Visit [wokwi.com](https://wokwi.com).
2. Create a new ESP32-CAM project.
3. Paste `firmware/diagram.json` into the diagram tab.
4. Paste `firmware/src/main.cpp` into the sketch tab.
5. Hit **Play** to simulate sensor readings without physical hardware.

---

## Appendix: Optional Multi-Batch Wi-Fi/MQTT Mode (`esp32cam` env)

If you ever scale up to 3 physical trays over Wi-Fi/MQTT (`pio run -e esp32cam -t upload`), `firmware/src/main.cpp` also supports `HX711 #2 (B2)` on `GPIO 1 (TX)` and `HX711 #3 (B3)` on `GPIO 3 (RX)` with shared `SCK` on `GPIO 12`. In that mode, unplug `GPIO 1` and `GPIO 3` from the extra HX711s while flashing via FTDI, then reconnect them after pressing `RST`.
