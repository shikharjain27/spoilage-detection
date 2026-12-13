# Verified Hardware Profile & Inventory (User Bench Rig)

**Last Verified:** 2026-12-13  
**Applies To:** Single-Node USB Serial Bench Rig (`esp32cam_usb_serial` / `/demo/hardware`)

This document is the authoritative record of the exact physical hardware modules, markings, jumper inventory, and tolerances on hand. Use it alongside [wiring-and-flashing.md](wiring-and-flashing.md) for breadboard layout, soldering prep, and firmware constants.

---

## 1. Exact Component Inventory & Specifications

### 1.1 ESP32-CAM & Programmer
| Item | Exact Spec / Status | Notes |
|---|---|---|
| **MCU + Camera** | **AI-Thinker ESP32-CAM** clone (**`OV3660`** camera printed on ribbon) | Two rows of 8 male header pins **pre-soldered** underneath (`22.86 mm` / `0.9"` row-to-row pitch; `27 mm` total PCB width). |
| **USB Programmer** | Clip-on **ESP32-CAM-MB** base (**Micro-USB** port) | Covers ESP32-CAM bottom pins when seated directly; lift off and bridge 4 lines (`5V, GND, U0T, U0R`) when running with sensors. |
| **USB Data Cable** | **Not yet on hand** | Must obtain a **Micro-USB data cable** (verify data pins, not charge-only). |
| **microSD Slot** | Keep **EMPTY** | `GPIO 12, 13, 14, 15` share the SD card bus. |

### 1.2 BMP280 Environmental Sensor
| Attribute | Exact Spec / Status | Wiring & Firmware Impact |
|---|---|---|
| **Chip & Board** | **BMP280** (rectangular metal sensor lid; **3.3V ONLY**, no onboard voltage regulator) | **Never connect `VCC` to `5V`** — strictly `3.3V`. Measures temperature & barometric pressure (no humidity). |
| **Pinout (6 pins)** | `VCC`, `GND`, `SCL`, `SDA`, `CSB`, `SDO` | Tie **`CSB → 3.3V`** (locks I2C mode) and **`SDO → GND`** (sets I2C address `0x76`). |
| **Soldering** | Male header pins **unsoldered** (currently push-fitted firmly) | Loose push-fit headers on I2C (`SDA`/`SCL`/`CSB`) cause intermittent `BMP280 not found` failures — solder cleanly before final assembly. |

### 1.3 MQ-135 Gas / VOC Sensor Module
| Attribute | Exact Spec / Status | Wiring & Firmware Impact |
|---|---|---|
| **Pinout (4 pins)** | `VCC`, `GND`, `DO`, `AO` — male headers **pre-soldered** | `VCC` requires **`5V`** (heater); leave `DO` unconnected. |
| **Safety Divider** | `AO` swings `0–5V`; ESP32 GPIOs are `3.3V max` | Wire `AO` through **`10 kΩ + 10 kΩ`** voltage divider (`0–2.5V` max) into `GPIO 15`. |
| **Onboard `RL` SMD** | Marked **`202` (`2 kΩ` / `2000 Ω`)** connected to `GND` | **Firmware action required:** update `MQ135_RL_OHM` in `firmware/src/main.cpp` from `10000.0f` to **`2000.0f`** before flashing. *(DOUT LED & DO pull-up resistors are marked `103` = `10 kΩ`.)* |

### 1.4 HX711 + Load Cell
| Attribute | Exact Spec / Status | Wiring & Firmware Impact |
|---|---|---|
| **Load Cell** | **1× `10 kg`** straight-bar load cell (4 wires: **Red, Black, White, Green**) | Half the sensitivity of a 5 kg bar — expect `CALIBRATION_B1` near `~210` (instead of `420`); calibrate with a known mass. |
| **HX711 Pinout** | Output (4 pins): `GND`, `DT`, `SCK`, `VCC`<br>Sensor (6 pads): `E+`, `E-`, `A-`, `A+`, `B+`, `B-` | Power `VCC` from **`3.3V`** so `DT` outputs `3.3V`-safe logic. Wire load cell: `Red→E+`, `Black→E-`, `White→A-`, `Green→A+`. Leave `B+`/`B-` open. |
| **Soldering** | Load cell wires **unsoldered** AND 4 output pins **unsoldered** (loose in holes) | **Must be soldered** (local repair shop recommended). Microvolt bridge signals will not read reliably through loose holes. |

### 1.5 Breadboard, Jumper Wires, Resistors & Tools
| Item | On Hand | Notes |
|---|---|---|
| **Breadboard** | **5× breadboards** mounted side-by-side on a rigid cardboard base | Gives plenty of room to keep `MQ-135` heater spaced away from `BMP280` so heater warmth doesn't skew ambient temperature; check each board's `+`/`-` rails and bridge `GND`/`5V`/`3.3V` across boards as needed. |
| **Jumper Wires** | **Abundant `M-M`, `M-F`, `F-F`** (updated inventory) | Enough to mount `ESP32-CAM` off-breadboard on `M-F` wires aimed down at the banana tray, with all sensors seated cleanly on the breadboard base. |
| **Resistors** | **`4× 10 kΩ`**, **`3× 4.7 kΩ`** | Use `2× 10 kΩ` for MQ-135 `AO` divider (`2` spare). Keep `2× 4.7 kΩ` as optional I2C pull-ups (`SDA`/`SCL → 3.3V`) only if BMP280 fails to detect. |
| **Tools** | No soldering iron or multimeter on hand | **Pre-presentation strategy:** Avoid last-minute soldering before the expo if push-fit / tight-loop + non-conductive toothpick-wedge contacts test steady on `BMP280` and `HX711`; solder permanently after the presentation (or only if `HX711` shows excessive floating noise during verification). |

---

## 2. Wire Routing & 5-Breadboard Layout (`#1` to `#5` Left-to-Right)

With abundant `M-M`, `M-F`, and `F-F` wires and **5 breadboards mounted side-by-side on cardboard** (`#1` leftmost → `#5` rightmost):
- **Breadboard `#1` (Far Left — Gas Zone):** `MQ-135` + `10 kΩ + 10 kΩ` divider (spaced away from `BMP280` so heater warmth doesn't skew temperature). Powered via Bottom `+5V` / `-` (`GND`) rails bridged from `#3 → #2 → #1`.
- **Breadboard `#2` (`3.3V` Climate Zone):** `BMP280` (6-pin I2C, `3.3V` only). Powered via Top `+3.3V` / `-` (`GND`) rails bridged from `#3 → #2`.
- **Breadboard `#3` (Central Power Hub + `HX711` + `ESP32-CAM-MB`):** Central hub right beside the camera stand (`#4`). Holds `ESP32-CAM-MB` (feeding `5V`/`GND` to rails), receives `3V3` from `ESP32-CAM` onto Top `+3.3V`, seats `HX711` (close to the load cell), and optionally relays `MQ-135` `Node X` / `BMP280` `SDA`/`SCL` if extra reach to the tall stand is needed.
- **Breadboards `#4` & `#5` (Right — Stand, Load Cell & White Tray):** Keep flat and clear for the `ESP32-CAM` overhead stand (aimed down via `M-F` wires) and the `10 kg` load cell + matte-white tray. Placing the hub at `#3` keeps `ESP32-CAM` `M-F` jumpers short (`~5–15 cm`) instead of stretching across all 5 boards.
- **No-Solder Contact Tip (Temporary Demo):** For unsoldered `BMP280` / `HX711` headers, seat the long side into the breadboard and wedge a tiny folded paper/cardboard shim under one side of the PCB so the plated holes press firmly against the pins. For the 4 bare `HX711` load-cell wires (`E+`, `E-`, `A-`, `A+`), loop each stripped copper tip neatly through its hole, twist snug, and press gently with a tiny non-conductive wooden toothpick tip if needed—verify stability in live telemetry before deciding whether soldering is required.

---

## 3. Firmware Alignment for This Hardware

In `firmware/src/main.cpp` (`esp32cam_usb_serial`), the following constants match the physical hardware above:
1. **`MQ135_RL_OHM`:** Set to **`2000.0f`** (matches onboard `202` = `2 kΩ` SMD resistor).
2. **`CALIBRATION_B1`:** Initialized to **`210.0`** as a starting estimate for the `10 kg` load cell (calibrate with a known test weight after Phase 3 assembly).
3. **`GPIO 16` PSRAM watchpoint:** `HX711_DOUT_B1` is currently mapped to `GPIO 16`. On some AI-Thinker ESP32-CAM boards, `GPIO 16` shares the PSRAM chip-select line when `-DBOARD_HAS_PSRAM` is enabled; if camera init + HX711 conflict during testing, reassign `HX711_DOUT_B1` to `GPIO 2`.
