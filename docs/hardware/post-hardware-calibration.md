# Antigravity Instructions: Post-Hardware Assembly & Real-Data Calibration

> **Audience:** Antigravity (AI Engineering Agent).  
> **When to execute:** Only **after** the finalized single-node physical hardware rig (`ESP32-CAM` + `ESP32-CAM-MB`, `BMP280`, `MQ-135` via `10k+10k` divider, `1x HX711` load cell, reused desk lamp lighting, and matte-white tray/paper background) is wired, flashed with `esp32cam_usb_serial` per [wiring-and-flashing.md](wiring-and-flashing.md), and streaming via `tools/serial_bridge.py` (or, for the optional Wi-Fi multi-batch build, MQTT + `/upload/composite`).  
> **Rule:** Preserve `PROJECT_CONTEXT.md` Sections 2 & 4.2 (frozen data contract). Put all tuned constants in `backend/config.py`, run `.venv/bin/pytest tests/` after each change, and update `docs/decisions.md` + `docs/vision_eval.md`.

---

## 1. Pre-Flight Verification Checklist
Before editing code, verify real hardware data is arriving cleanly:
- **Finalized Single-Node USB Serial Rig (`/demo/hardware`):**
  1. Confirm `python -m tools.serial_bridge --server http://127.0.0.1:8000` shows connected status and `parse_errors == 0`.
  2. Confirm `/demo/hardware` (`GET /api/demo/hardware/state`) displays live `temp_c`, `pressure_hpa`, `gas_res_ohm`, `weight_g`, and recent JPEG captures from the `ESP32-CAM`.
- **Optional Multi-Batch Wi-Fi/MQTT Rig (`/api/v1/*` or legacy `/api/*`):**
  1. Confirm MQTT broker (Mosquitto) is receiving live `spoilage/ambient/telemetry` and `spoilage/<batch_id>/weight` (`source="live"`).
  2. Confirm `POST /upload/composite` (or `/upload/<batch_id>`) has saved real JPEG frames in `data/uploads/composite_*.jpg` and `data/uploads/B*_*.jpg`.
  3. Check `GET /api/meta` -> verify `rejected_readings == 0`.

---

## 2. Codebase Changes to Perform After Real Hardware Input

### 2.1 Camera Framing & Background Check (`backend/config.py`, `vision/cropper.py`)
- **Single-Batch USB Serial Rig:** Verify the overhead camera cleanly frames the single white tray/paper background with minimal desk bleed (no `MultiBatchCropper` ROI slicing needed for `/demo/hardware`).
- **Optional Multi-Batch Composite Rig:** If using `POST /upload/composite`, inspect `data/uploads/composite_*.jpg` captures, measure normalized `[0.0, 1.0]` bounding boxes `(xmin, ymin, xmax, ymax)` for trays `B1`, `B2`, `B3`, and `REF`, and update `DEFAULT_ROI_LAYOUT` in `backend/config.py`.

### 2.2 Tray Background Masking & Vision Model Validation (`vision/feature_extractor.py`, `vision/normalizer.py`, `vision/classifier.py`, `backend/config.py`)
- **Action 1 (Foreground Mask Audit):** Run `inspect_foreground_mask()` from `vision/feature_extractor.py` on real normalized crops `data/uploads/B*_*.jpg`.
  - Expected: `0.15 <= fg_fraction <= 0.75` and `used_fallback_full_frame == 0.0`.
  - If `fg_fraction > 0.85` (background is not being masked out) or `LightingNormalizer` under/over-exposes under the physical desk lamp:
    - Confirm whether the physical tray is bright white/light-matte (`V > 0.88`).
    - Tune `LIGHTING_TARGET_GRAY_VAL` / `LIGHTING_PRESERVE_HIGHLIGHTS` in `backend/config.py` or adjust background masking in `vision/feature_extractor.py` (never break dark sugar-spot detection on bananas).
- **Action 2 (Real-Rig Accuracy & Drift Check):** Compare `VISION_MODEL="rf"` vs `VISION_MODEL="hsv"` against human ground-truth ripeness labels logged during the real run:
  - Record accuracy / Spearman correlation in `docs/vision_eval.md`.
  - If RF underperforms HSV on real rig frames due to domain shift, either fine-tune/retrain `vision/evaluate_baseline.py` with a grouped split including real rig photos (zero fruit-ID overlap) OR switch `VISION_MODEL` default in `backend/config.py` to `"hsv"` and notify the user.

### 2.3 MQ-135 Gas Baseline & Air-Quality Threshold Recalibration (`backend/config.py`, `backend/crud.py`, `firmware/src/main.cpp`)
- **Action:** Export the real run's ambient telemetry via `GET /api/telemetry/export/csv?source=live`.
- **Inspect:**
  1. Confirm `MQ135_RL_OHM` in `firmware/src/main.cpp` matches the actual SMD resistor (`103` = `10 kΩ`, `102` = `1 kΩ`) on your MQ-135 module.
  2. How many initial readings exhibit MQ-135 heater stabilization drift after power-on.
  3. Clean-air `gas_res_ohm` ($R_s$) median vs. late-ripening / overripe `gas_res_ohm` drop (`deviation_pct`).
- **Edit target (`backend/config.py`):**
  - Tune `GAS_BURN_IN_SKIP_READINGS` (currently `2`), `GAS_BASELINE_WINDOW_READINGS` (currently `5`), and `GAS_FALLBACK_BASELINE_OHM` (currently `45000.0`).
  - Calibrate `GAS_AIR_QUALITY_RISING_DEV_PCT` (currently `10.0`) and `GAS_AIR_QUALITY_HIGH_DEV_PCT` (currently `25.0`) to match observed VOC drops; update comments to document empirical calibration.
- **Operational note:** Call `POST /api/gas-baseline/reset` whenever starting a fresh physical storage run.

### 2.4 HX711 Weight Calibration & Tare Tolerance (`firmware/src/main.cpp`, `backend/config.py`)
- **Action:** Verify `CALIBRATION_B1` (and `CALIBRATION_B2`/`CALIBRATION_B3` if running the optional 3-batch Wi-Fi build) in `firmware/src/main.cpp` using known reference masses (see `docs/hardware/wiring-and-flashing.md` Section 6).
- **Edit target (`backend/config.py`):** Inspect empty/low-load HX711 noise in `WeightReading` rows; tighten or adjust `WEIGHT_NEGATIVE_TOLERANCE_G` (currently `-20.0` g) based on measured ADC jitter.
- **Verify:** Confirm `crud.calculate_weight_loss_rate()` produces physically plausible `%/day` slopes without ADC spikes distorting `calculate_transpiration_factor()`.

### 2.5 Fusion Calibration & Chilling-Injury Verification (`backend/config.py`, `backend/fusion.py`, `docs/decisions.md`)
- **Action:** Evaluate predicted `predicted_rsl_days` against actual observed days-to-sell-by on the real batches:
  - Tune `K_NOMINAL_STAGES_PER_DAY`, `TRANSPIRATION_NOMINAL_PCT_DAY`, `FUSION_WEIGHT_*` (currently `0.30` temp / `0.25` transpiration / `0.25` vision / `0.20` VOC), and `VISION_CLASS_ANCHORS` in `backend/config.py` to target `MAE <= 1.5 days` and `>= 80%` pairwise ranking agreement (`PROJECT_CONTEXT.md` Section 10).
  - Verify `CHILLING_THRESHOLD_C` (`12.0°C`), `CHILLING_SLOPE_PER_DEG_C` (`0.25`), and `CHILLING_MAX_MULTIPLIER` (`2.0`) against a primary post-harvest physiology reference and document the citation in `docs/decisions.md`.

### 2.6 Optional Device Token Auth Activation (`backend/config.py`, `firmware/src/main.cpp`)
- **Action (only when hardening for deployment/expo network):**
  1. Add `http.addHeader("X-Device-Token", DEVICE_TOKEN);` in `firmware/src/main.cpp` for `/upload/composite` and any HTTP telemetry fallback.
  2. Set `SPOILAGE_DEVICE_TOKEN` in the server environment (never commit production secrets to Git).
  3. Set `ENABLE_DEVICE_TOKEN_AUTH = True` in `backend/config.py` (or env `ENABLE_DEVICE_TOKEN_AUTH=true`).

### 2.7 Replace Simulated Reference Run With Real Recorded Hardware Run (`simulator/record_runner.py`, `data/recorded_run/`)
- **Action:** Package the captured real multi-day `BMP280 + MQ-135`, `HX711`, and `ESP32-CAM` history into `data/recorded_run/run_metadata.json` and `data/recorded_run/images/` (preserving `source="recorded"` provenance) so the dashboard's **Recorded run** mode showcases genuine hardware logs instead of synthetic generator output.
- **Verification:** Run `POST /api/recorded-run/load`, confirm `GET /api/batches` reports `source_type == "recorded"` and `is_stale == False`, and verify the dashboard renders real photo history and charts.

---

## 3. Final Verification Gate After Executing This File
1. Run `.venv/bin/pytest tests/ -q` — all tests must pass.
2. Run `.venv/bin/python vision/evaluate_baseline.py` if vision dataset/model was updated.
3. Commit changes on a descriptive branch (never directly on `main`) and report exact metrics and before/after diffs to the user.
