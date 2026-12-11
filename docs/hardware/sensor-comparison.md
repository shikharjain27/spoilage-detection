# Sensor Architecture Notes: `BMP280 + MQ-135` (Finalized) vs. Legacy `BME680`

This document records the hardware change from `BME680` to **`BMP280 + MQ-135`** (with humidity removed) on our single-node **ESP32-CAM + ESP32-CAM-MB + 1× HX711** setup.

---

## 1. Current Hardware Summary

- **Finalized Rig:** `ESP32-CAM` + `ESP32-CAM-MB` + `BMP280` (3.3V I2C on `GPIO 13/14`) + `MQ-135` (`5V` heater, `AO` through a `10 kΩ + 10 kΩ` divider into `GPIO 15`) + `1× 5 kg Load Cell + HX711` (`GPIO 16/12`).
- **Removed Signal:** Relative humidity (`rh_pct`) has been removed across firmware, backend schemas, database models, fusion heuristic, simulator, and UI.
- **Added Signal:** Barometric pressure (`pressure_hpa`) from `BMP280` is recorded alongside ambient temperature (`temp_c`) and `MQ-135` resistance (`gas_res_ohm`).

---

## 2. Side-by-Side Technical Comparison

| Criteria | Finalized: `BMP280 + MQ-135` | Legacy: `BME680` |
|---|---|---|
| **What it measures** | Temp & Barometric Pressure (`BMP280`), Broad VOCs/NH3/Aroma (`MQ-135` $R_s$) | Temp, RH, Pressure, Broad VOCs (`gas_res_ohm`) |
| **ESP32-CAM pins needed** | `GPIO 13/14` (I2C) + `GPIO 15` (`ADC2_CH3`) | `GPIO 13/14` (I2C only) |
| **Voltage safety** | `BMP280` is 3.3V native; `MQ-135 AO` (`0–5V`) uses **`10 kΩ + 10 kΩ` divider** → `0–2.5V` safe for ESP32 | `3.3V` native |
| **Wi-Fi vs USB Serial** | Runs in `esp32cam_usb_serial` (Wi-Fi OFF, so `ADC2` on `GPIO 15` works reliably). *(If ever moving to Wi-Fi mode, add an I2C `ADS1115` ADC because ESP32 disables `ADC2` when Wi-Fi is active.)* | Works in both USB and Wi-Fi modes |
| **Power & heat** | `MQ-135` heater draws ~150 mA at 5V; keep `BMP280` spaced a few cm away from `MQ-135` so heater warmth doesn't skew ambient temperature | `< 15 mA` pulsed heater |
| **MicroSD card slot** | Must remain **empty** (`GPIO 12–15` shared with SD slot) | Must remain **empty** |
