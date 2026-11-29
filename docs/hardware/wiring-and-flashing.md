# ESP32-CAM Wiring, Flashing & Calibration Guide

This guide provides practical, step-by-step instructions for assembling and programming the single physical hardware sensing node.

---

## 1. Pin Assignment & Connection Blueprint

The ESP32-CAM has limited external pins because the OV2640 camera occupies most GPIOs. This proven pin configuration resolves all conflicts:

| Component | Component Pin | ESP32-CAM Pin | Wiring Color (Suggested) | Notes |
|---|---|---|---|---|
| **Power** | 5V / VCC | 5V | Red | External regulated 5V 2A adapter |
| **Power** | GND | GND | Black | Common ground rail |
| **BME680** | VIN | 3.3V / 5V | Red | Runs on 3.3V from ESP32 |
| **BME680** | GND | GND | Black | Common ground |
| **BME680** | SDA | **GPIO 13** | Green | Software I2C Data (4.7kΩ pullup) |
| **BME680** | SCL | **GPIO 14** | Blue | Software I2C Clock (4.7kΩ pullup) |
| **HX711 #1 (B1)** | SCK (Clock) | **GPIO 12** | Orange | Shared clock line for all 3 scales |
| **HX711 #1 (B1)** | DT (Data) | **GPIO 16** | Purple | Dedicated data line |
| **HX711 #2 (B2)** | SCK (Clock) | **GPIO 12** | Orange | Connected to shared GPIO 12 |
| **HX711 #2 (B2)** | DT (Data) | **GPIO 1 (TX)** | Yellow | Reconnect AFTER flashing firmware |
| **HX711 #3 (B3)** | SCK (Clock) | **GPIO 12** | Orange | Connected to shared GPIO 12 |
| **HX711 #3 (B3)** | DT (Data) | **GPIO 3 (RX)** | White | Reconnect AFTER flashing firmware |

---

## 2. FTDI / USB-to-UART Flashing Procedure

Since the ESP32-CAM lacks an onboard micro-USB programming chip, flash it using an FTDI adapter:

```
[FTDI Programmer (3.3V/5V)]            [ESP32-CAM]
       VCC (5V) -----------------------------> 5V
       GND ----------------------------------> GND
       TXD ----------------------------------> U0RXD (GPIO 3)
       RXD ----------------------------------> U0TXD (GPIO 1)

       [Flashing Jumper]:
       GPIO 0 -------------------------------> GND (Connect ONLY during flashing)
```

### Flashing Steps:
1. **Prepare Connections:** Connect FTDI to ESP32-CAM as shown above. Connect **GPIO 0 to GND** with a jumper wire.
2. **Disconnect HX711 #2 & #3:** Ensure data lines on GPIO 1 and GPIO 3 are unplugged while flashing so they do not interfere with serial programming.
3. **Plug into Laptop:** Plug the FTDI USB into your computer.
4. **Flash Code:**
   * Using Arduino IDE or PlatformIO: Select board **"AI Thinker ESP32-CAM"**.
   * Set Upload Speed to `115200` or `921600`.
   * Click **Upload**.
5. **Reboot into Normal Mode:**
   * Disconnect GPIO 0 from GND.
   * Press the tiny **RST / RESET** button on the back of the ESP32-CAM.
   * Reconnect GPIO 1 and GPIO 3 to the HX711 #2 and #3 data lines.
   * The ESP32-CAM will connect to your Wi-Fi and start transmitting.

---

## 3. Load Cell Tare & Weight Calibration

Each load cell + HX711 combination produces raw ADC counts that must be converted to grams:

1. **Tare:** Start with empty trays; `scale.tare()` sets the zero-gram baseline on boot.
2. **Calibration Factor:** Place a known test weight (e.g., a 200g object or phone):
   $$\text{Calibration Factor} = \frac{\text{Raw ADC Counts}}{\text{Known Weight in Grams}}$$
3. Update `CALIBRATION_B1`, `CALIBRATION_B2`, and `CALIBRATION_B3` in `firmware/src/main.cpp` (typical values: `400.0`–`440.0` counts/gram).

---

## 4. Wokwi Simulation Testing (Without Physical Hardware)

You can verify the firmware logic in the free online Wokwi simulator:
1. Visit [wokwi.com](https://wokwi.com).
2. Create a new ESP32-CAM project.
3. Paste `firmware/diagram.json` into the diagram tab.
4. Paste `firmware/src/main.cpp` into the sketch tab.
5. Hit **Play** to simulate sensor readings without needing physical hardware!
