# ESP32-CAM Wiring, Flashing & Debugging Guide (`BMP280 + MQ-135 + HX711`)

This guide covers assembling, wiring, flashing, calibrating, and debugging the **finalized single-node USB Serial hardware rig** (`esp32cam_usb_serial`):
*(For the exact verified bench inventory, pinouts, resistor markings, and wire-count notes, see [hardware-profile.md](hardware-profile.md).)*
- `1× AI-Thinker ESP32-CAM` (with OV2640 camera)
- `1× ESP32-CAM-MB` USB-to-Serial programmer base (CH340, Micro-USB)
- `1× BMP280` 6-pin temperature & barometric pressure breakout (`I2C`, **3.3V only**, `CSB→3.3V`, `SDO→GND`) *(Note: "BMP230" is a typo for Bosch `BMP280`)*
- `1× MQ-135` air-quality / VOC gas sensor module (`5V` heater, onboard `RL = 2 kΩ` / `202`, analog `AO` via `10 kΩ + 10 kΩ` divider)
- `1× 10 kg Load Cell + HX711` 24-bit ADC module (`4` wires: Red/Black/White/Green)
- **Resistors on hand:** `4× 10 kΩ` (2 used for voltage divider) and `3× 4.7 kΩ` (optional I2C pull-ups)
- **Breadboard & Jumpers:** `830-pin` breadboard; `Many M-M`, `4× M-F`, `4× F-F` DuPont wires

> **CRITICAL RULE:** Keep the **microSD card slot on the ESP32-CAM EMPTY**. `GPIO 12, 13, 14, 15` are shared with the microSD interface, so leaving the slot empty keeps all sensor pins free.

---

## 1. Inventory Check: What You Have vs. Still Need (+ Household Substitutes)

### 1.1 Parts You Already Have
- AI-Thinker `ESP32-CAM` + `ESP32-CAM-MB` flashing module
- `1×` 5 kg Load Cell + `HX711` amplifier
- `1×` `BMP280` sensor module + `1×` `MQ-135` sensor module
- `4.7 kΩ` and `10 kΩ` resistors
- Assorted DuPont jumper wires (`M-M`, `M-F`, `F-F`)

### 1.2 Items Still Needed & Household Substitutes
| Needed Item | Why Needed | Household / Free Alternative | Must Buy? |
|---|---|---|---|
| **Micro-USB Data Cable** (check data pins, not charge-only!) | Connects `ESP32-CAM-MB` to laptop for flashing + live serial telemetry | Any old Android phone/power-bank USB data cable | Only if none at home |
| **400-pin Breadboard** | Holds `10 kΩ + 10 kΩ` divider & shared `5V`/`3.3V`/`GND` power rails cleanly | Can twist/solder resistor divider leads & wrap with electrical tape, or make shared `GND`/`5V` splices, though a ₹50 breadboard is far safer and cleaner | Recommended (~₹50) |
| **Soldering Iron + Solder Wire** | **Required** if: (a) load cell's 4 bare wires aren't attached to `HX711` (`E+`, `E-`, `A-`, `A+`), OR (b) `BMP280`/`HX711` pin headers came loose in the bag | Borrow from lab/friend, OR ask any local TV/mobile repair shop to solder the 4 load-cell wires + headers for **₹20–₹50** | Only if headers/load cell are unsoldered |
| **M4 Screws, Nuts & Spacers/Washers** | Mounts the load cell cantilevered so the bar can flex freely under load | Rigid cardboard/plywood blocks + strong zip-ties, bottle-cap spacers, or long screws/bolts from hardware drawer (must keep the middle & load end elevated!) | Optional (~₹30) |
| **Matte-White Tray + Desk Lamp** | Even illumination + white background expected by `LightingNormalizer` & foreground mask | White A4 paper taped onto a stiff cardboard/plastic plate + household study lamp | ₹0 (household) |
| **5V 2A Phone Charger** *(optional backup)* | If laptop USB port browns out from `MQ-135` (~150 mA) + `ESP32-CAM` (~200–300 mA spikes) | Any 5V smartphone charger + spare USB cable (share `GND` with ESP32-CAM!) | ₹0 (household) |
| **Digital Multimeter** *(helpful for debugging)* | Verify the `10 kΩ + 10 kΩ` divider outputs `≤ 2.5V` before plugging into `GPIO 15` | Borrow at college lab during assembly | Optional |

---

## 2. Pre-Assembly Soldering & Mechanical Mounting

### 2.1 Soldering Check (Do This First)
Inspect your modules before wiring:
1. **5 kg Load Cell → HX711 (`E+`, `E-`, `A-`, `A+`):**
   If the 4 thin colored wires from the load cell are bare (not already soldered to the HX711 PCB), solder them to the `HX711` pads:
   - `Red` → `E+`
   - `Black` → `E-`
   - `White` → `A-`
   - `Green` → `A+`
   *(Twisting wires into HX711 holes causes noisy/floating readings — solder these 4 joints.)*
2. **Header Pins:** If `BMP280` (`VCC, GND, SCL, SDA, [CSB, SDO]`) or `HX711` (`VCC, GND, DT, SCK`) arrived with unsoldered male header strips, solder them cleanly so DuPont jumpers fit snugly.

### 2.2 Load Cell Mechanical Mounting
A straight-bar load cell only measures weight when it bends slightly under load:
1. Look for the **arrow stamped on the side** of the aluminum bar (pointing down on the load end).
2. Anchor the **opposite (fixed) end** tightly to a stiff wooden board or thick laminated cardboard base, using washers/spacers (`~5–10 mm` gap) so the bar does not touch the base.
3. Attach a flat **matte-white plastic plate or stiff cardboard tray** (covered with clean white A4 paper) to the **load end** (where the arrow points), again with a spacer so the tray touches **only** the load-end mounting holes.
4. Confirm pressing down lightly on the tray flexes only the bar and nothing scrapes the base.

---

## 3. MQ-135 Voltage Divider Math (Protect Your 3.3V ESP32-CAM!)

The `MQ-135` module runs on **5V** (`VCC`) and its analog output (`AO`) can swing up to **0V–5.0V**, while ESP32 GPIOs are strictly **3.3V max**. Using two of your **`10 kΩ` resistors** creates an exact **2:1 voltage divider**:

```
MQ-135 [AO] ────[ 10 kΩ (R1) ]────┬────> ESP32-CAM [GPIO 15]
                                  │
                            [ 10 kΩ (R2) ]
                                  │
                                [GND]
```

- At `V_AO = 5.0V` (worst-case max): `V_GPIO15 = 5.0 × (10 / (10 + 10)) = 2.50 V` (100% safe for 3.3V ESP32, and inside the ESP32 ADC's linear range!).
- Firmware (`firmware/src/main.cpp`) automatically multiplies the measured millivolts by `MQ135_DIVIDER_RATIO = 2.0` and converts $V_{AO}$ to sensor resistance $R_s$ (`gas_res_ohm`):
  $$R_s = R_L \times \left(\frac{5.0 - V_{AO}}{V_{AO}}\right), \quad R_L = 10\,\text{k}\Omega$$
- **Important:** Do **not** use `4.7 kΩ` (top) + `10 kΩ` (bottom), because `5.0 × 10 / 14.7 = 3.40 V`, which slightly exceeds 3.3V at full swing. Always use **`10 kΩ` + `10 kΩ`**.

---

## 4. Step-by-Step Wiring & ESP32-CAM-MB Connection

### Important Note About Using `ESP32-CAM-MB` During Runtime
When the `ESP32-CAM` is plugged straight into the `ESP32-CAM-MB` female headers, the `MB` module covers the ESP32-CAM pins! Use this two-step workflow:
1. **For Flashing:** Seat the `ESP32-CAM` directly onto the `ESP32-CAM-MB` module, plug USB into your laptop, and flash firmware.
2. **For Wiring & Running Sensors:** Unplug USB, lift the `ESP32-CAM` off the `ESP32-CAM-MB`, and connect **4 `M-F` jumper wires** from the `ESP32-CAM-MB` female socket to the `ESP32-CAM` / breadboard power rails:
   - `ESP32-CAM-MB [5V]` → Breadboard `+5V` rail → `ESP32-CAM [5V]`
   - `ESP32-CAM-MB [GND]` → Breadboard `GND` rail → `ESP32-CAM [GND]`
   - `ESP32-CAM-MB [U0T]` (pin aligned with ESP32-CAM `U0R`) → `ESP32-CAM [U0R / GPIO 3]`
   - `ESP32-CAM-MB [U0R]` (pin aligned with ESP32-CAM `U0T`) → `ESP32-CAM [U0T / GPIO 1]`
   *(Tip: Look at how the ESP32-CAM sits in the MB socket—connect the 4 pins straight across to the exact same positions on the ESP32-CAM!)*

> **Breadboard Tip for ESP32-CAM:** Because the ESP32-CAM's two pin rows are 9 holes apart (spanning `a` to `j` on a standard 400-pin breadboard), don't plug the ESP32-CAM into a single breadboard if you need side holes—instead, keep the ESP32-CAM mounted on its overhead camera stand and plug **`F-M` / `F-F` DuPont jumpers** directly onto its bottom male header pins, routing power/GND/divider signals to the breadboard!

### Complete Pin-by-Pin Connection Table

Follow these steps **in exact order** (with USB **UNPLUGGED**):

1. **Step 1 — Common Power & Ground Rails (Breadboard):**
   - `ESP32-CAM [3V3]` → Breadboard **`3.3V` rail** *(for BMP280 and HX711)*.
   - `ESP32-CAM [GND]` → Breadboard **`GND` rail** *(common ground for everything)*.
   - `ESP32-CAM-MB [5V]` → Breadboard **`5V` rail** → `ESP32-CAM [5V]` *(powers ESP32-CAM + MQ-135 heater)*.
   - `ESP32-CAM-MB [GND]` → Breadboard **`GND` rail**.
2. **Step 2 — UART0 Serial Link (ESP32-CAM-MB ↔ ESP32-CAM):**
   - `ESP32-CAM-MB [U0T]` (socket matching `U0R`) → `ESP32-CAM [U0R / GPIO 3]`
   - `ESP32-CAM-MB [U0R]` (socket matching `U0T`) → `ESP32-CAM [U0T / GPIO 1]`
3. **Step 3 — BMP280 (I2C, 3.3V):**
   - `BMP280 [VCC]` → Breadboard **`3.3V` rail** *(Never 5V on a 3.3V-only GY-BMP280!)*
   - `BMP280 [GND]` → Breadboard **`GND` rail**
   - `BMP280 [SDA]` → `ESP32-CAM [GPIO 13]`
   - `BMP280 [SCL]` → `ESP32-CAM [GPIO 14]`
   - *(Only if your BMP280 has 6 pins: tie `CSB` → `3.3V` to lock I2C mode, and tie `SDO` → `GND` for address `0x76` or leave `SDO` → `3.3V` for `0x77`.)*
   - *(Backup I2C pull-ups: Only add your `4.7 kΩ` resistors from `GPIO 13 → 3.3V` and `GPIO 14 → 3.3V` if BMP280 fails to respond at `0x76`/`0x77`.)*
4. **Step 4 — HX711 + Load Cell:**
   - `HX711 [VCC]` → Breadboard **`3.3V` rail** *(keeps `DT` at 3.3V safe logic)*
   - `HX711 [GND]` → Breadboard **`GND` rail**
   - `HX711 [SCK]` → `ESP32-CAM [GPIO 12]`
   - `HX711 [DT]` → `ESP32-CAM [GPIO 16]`
5. **Step 5 — MQ-135 (5V Heater + 10k/10k Voltage Divider):**
   - `MQ-135 [VCC]` → Breadboard **`5V` rail**
   - `MQ-135 [GND]` → Breadboard **`GND` rail**
   - `MQ-135 [AO]` → **`10 kΩ` resistor #1** → Breadboard junction node **`X`**
   - Breadboard junction node **`X`** → **`10 kΩ` resistor #2** → Breadboard **`GND` rail**
   - Breadboard junction node **`X`** → `ESP32-CAM [GPIO 15]` *(Verify with multimeter first if possible: voltage at `X` must be `< 3.0V`!)*
   - Leave `MQ-135 [DO]` unconnected.

---

## 5. Flashing Firmware (`esp32cam_usb_serial`)

1. Seat the `ESP32-CAM` directly on the `ESP32-CAM-MB` board (nothing else wired yet).
2. Connect the `ESP32-CAM-MB` to your laptop with a **micro-USB data cable**.
3. Check the serial port on Linux: `ls /dev/ttyUSB* /dev/ttyACM*` (usually `/dev/ttyUSB0`; ensure your user is in `dialout`: `sudo usermod -aG dialout $USER`).
4. Flash with PlatformIO:
   ```bash
   cd firmware
   pio run -e esp32cam_usb_serial -t upload
   ```
   *(If flashing stalls at `Connecting......`, hold the **`IO0` / `BOOT`** button on the `ESP32-CAM-MB`, tap **`RST`**, wait 1s, and release `IO0`.)*
   *(Or in Arduino IDE: board **"AI Thinker ESP32-CAM"**, add `-DTRANSPORT_USB_SERIAL`, install `Adafruit BMP280 Library`, `Adafruit Unified Sensor`, `HX711`, `ArduinoJson`, and click **Upload**.)*
5. Tap **`RST`** on the `ESP32-CAM` / `MB` module and open Serial Monitor at `115200` baud to confirm boot logs.

---

## 6. Step-by-Step Hardware Debugging Plan (One Signal at a Time)

Never debug all 4 peripherals at once. Follow this sequence and stop at the first step that fails:

### Phase 0: ESP32-CAM + MB Boot & Camera Check (No Sensors Attached)
1. Flash `esp32cam_usb_serial` with the ESP32-CAM seated on the MB module.
2. Open Serial Monitor (`pio device monitor -b 115200`) and tap `RST`.
3. **Pass criteria:** You see:
   - `[NODE] Booting Smart Post-Harvest Node...`
   - `[CAM] Camera initialized successfully.`
   - Note: `[BMP280] Could not find BMP280 sensor...` is **expected** right now because BMP280 isn't wired yet.
4. **If `Brownout detector was triggered`:** Your USB cable or laptop port cannot supply enough current — try a shorter/thicker USB data cable or a powered USB hub.
5. **If `Camera init failed (0x105 / 0x20001)`:** Unplug USB, gently unlatch the OV2640 ribbon connector, reseat the ribbon cable squarely, and re-latch.

### Phase 1: BMP280 Bring-Up (I2C Temperature & Pressure)
1. Unplug USB, lift ESP32-CAM off the MB board, and wire **only** Step 1 (Power/GND), Step 2 (UART0 `U0T/U0R`), and Step 3 (`BMP280` on `GPIO 13` SDA / `GPIO 14` SCL, `VCC = 3.3V`).
2. Plug USB back in and open Serial Monitor (`115200`).
3. **Pass criteria:**
   - `[BMP280] Found at I2C 0x76.` (or `0x77`)
   - JSON lines appear every second: `{"type":"telemetry","temp_c":26.4,"pressure_hpa":1012.3,"gas_res_ohm":...,"weight_g":0.0}`
   - Touch the BMP280 metal can gently with your finger and watch `temp_c` climb by `1–3°C`.
4. **If BMP280 not found:**
   - Swap `SDA` (`GPIO 13`) and `SCL` (`GPIO 14`) to verify they aren't reversed.
   - If it's a 6-pin module, confirm `CSB` is tied to `3.3V` and `SDO` to `GND`.
   - Add your `4.7 kΩ` pull-up resistors from `GPIO 13 → 3.3V` and `GPIO 14 → 3.3V`.

### Phase 2: MQ-135 Bring-Up (Safety Check + VOC Sensitivity)
1. Unplug USB and wire Step 5 (`MQ-135` `VCC=5V`, `GND`, and `10 kΩ + 10 kΩ` divider), **WITHOUT connecting node `X` to `GPIO 15` yet** if you have a multimeter!
2. Plug USB in, wait 60 seconds for the MQ-135 heater to warm up (the MQ-135 module metal mesh will feel slightly warm — that's normal).
3. **Safety check (with multimeter if available):** Measure DC voltage between node `X` and `GND`. It should be `~0.3V – 1.8V` in clean air (strictly `< 2.6V`). Unplug USB and connect node `X` → `GPIO 15`.
4. **Pass criteria:**
   - Boot log prints `[MQ135] ADC GPIO 15 initialized (boot divider read: ... mV, Rs=... Ohm).`
   - In clean air, `gas_res_ohm` stabilizes (typically `15,000 – 80,000 Ω`).
   - Hold a cotton swab with hand sanitizer/rubbing alcohol (or blow warm breath) 5 cm from the MQ-135 mesh: `gas_res_ohm` must **drop sharply** within 2–5 seconds and recover in fresh air!
5. **If ESP32 resets or browns out when MQ-135 is added:** The MQ-135 heater pulls `~150 mA` continuously. Power the `5V` breadboard rail from a separate **5V 2A phone charger** (keeping `MB GND`, `ESP32 GND`, and `charger GND` tied together, and do **not** connect the charger's `5V` to the laptop's `5V` pin!).
6. **If `gas_res_ohm` is pinned at `100` or `990000`:** Check the `10 kΩ + 10 kΩ` divider wiring (`GND` leg missing → reads 5V/saturated; `AO` leg loose → floats/reads near 0V). Also check if your MQ-135 board's onboard SMD resistor `RL` is labeled `102` (`1 kΩ`) instead of `103` (`10 kΩ`) and update `MQ135_RL_OHM` in `firmware/src/main.cpp` if needed.

### Phase 3: HX711 + Load Cell Bring-Up & Calibration
1. Unplug USB and wire Step 4 (`HX711` `VCC=3.3V`, `GND`, `SCK=GPIO 12`, `DT=GPIO 16`).
2. Plug USB in with **empty tray** on the load cell (it auto-tares at boot).
3. **Pass criteria:**
   - `weight_g` stays near `0.0` (±2 g) when empty.
   - Place a known weight (e.g. a `200 g` phone or `500 ml` water bottle = ~500 g) on the tray.
4. **Calibrate `CALIBRATION_B1`:**
   - Suppose a `200 g` known object reads `185.0 g` with default `CALIBRATION_B1 = 420.0`:
     $$\text{New CALIBRATION\_B1} = 420.0 \times \frac{185.0}{200.0} = 388.5$$
   - If it reads **negative** (`-185.0 g`), flip the sign (`-420.0`) or swap `A+`/`A-` wires.
   - Update `CALIBRATION_B1` in `firmware/src/main.cpp` and re-upload.

### Phase 4: Full End-to-End Integration (`/demo/hardware`)
1. Close any Serial Monitor window (only one program can hold `/dev/ttyUSB0`!).
2. Start the FastAPI server in terminal 1:
   ```bash
   .venv/bin/uvicorn backend.app:app --host 0.0.0.0 --port 8000
   ```
3. Start the Python Serial Bridge in terminal 2:
   ```bash
   .venv/bin/python -m tools.serial_bridge --server http://127.0.0.1:8000
   ```
4. Open `http://127.0.0.1:8000/demo/hardware` in your browser:
   - Verify the pill turns green: **`USB Live · /dev/ttyUSB0`**.
   - Watch 1 Hz live `Weight`, `Temp (BMP280)`, `Pressure (BMP280)`, and `VOC Air (MQ-135)` update, plus camera snapshots every 15s!
   - Place a ripe/green banana on the white tray under your desk lamp and verify the RF vision stage + fused `days left` match reality.

---

## 7. Wokwi Simulation Testing (Without Physical Hardware)

You can verify the firmware wiring in the free online Wokwi simulator (`firmware/diagram.json` models `ESP32-CAM`, `wokwi-bmp180` as a built-in I2C proxy for `BMP280`, `wokwi-gas-sensor` for `MQ-135` with two `10 kΩ` resistors on `GPIO 15`, and `HX711` on `GPIO 16/12`):
1. Visit [wokwi.com](https://wokwi.com) and create a new ESP32-CAM project.
2. Paste `firmware/diagram.json` into `diagram.json` and `firmware/src/main.cpp` into the sketch.
3. Hit **Play** to inspect serial JSON output.
