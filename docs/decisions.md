# Architectural & Integration Decisions Log

This document records the engineering decisions made when integrating components from `GouravS-07/banana-spoilage-prototype` into this repository.

---

### 1. Hardware Topology & Primary Output Preserved (2026-12-01)
- **Decision:** Keep 1 shared BME680, 3× HX711 load cells, 1 ESP32-CAM, MQTT + HTTP ingestion, Remaining Shelf Life (RSL in days), and continuous `1.0–7.0` ripeness stage. Do not adopt per-batch DHT22/MQ-135 nodes or replace RSL days with a `0–100` risk score.
- **Reason:** Matches `PROJECT_CONTEXT.md` Section 2 (₹5,000 budget, multi-batch ROI camera + load cell architecture) and the vendor-facing `SELL-FIRST` product contract.

### 2. Vision Classifier: RF Primary + HSV Fallback (`VISION_MODEL=rf|hsv`) (2026-12-01)
- **Decision:** Adopt a locally retrained color/dark-spot Random Forest (`rf_cavendish_v1.joblib`, 200 trees, depth 12, `scikit-learn==1.8.0`) as the default vision classifier (`VISION_MODEL="rf"`), keeping the existing HSV heuristic (`hsv-heuristic-v0`) as an explicit fallback on missing artifacts, untrusted paths, or `scikit-learn` version mismatch. Keep MobileNet/PyTorch as a stretch goal.
- **Reason:** On a strict grouped split (`0` stem/MD5 overlap, `n=697`) of the Chuquimarca Real Cavendish dataset (`CC BY 4.0`), RF achieved `88.67%` accuracy (`0.8673` macro-F1) vs. HSV's `60.83%` (`0.5194` macro-F1). See `docs/vision_eval.md` for full grouped CV and domain-shift results.

### 3. Class-to-Stage Mapping & Uncertainty Reporting (2026-12-01)
- **Decision:** Map the 4 RF class probabilities onto continuous `1.0–7.0` via expected value over anchor assumptions (`UNDER_RIPE=1.5`, `HALF_RIPE=3.0`, `RIPE=5.0`, `OVER_RIPE=6.5`), applying a bounded brown-spot nudge into `[6.0, 7.0]` only when `OVER_RIPE` is the argmax. Always expose `top_class_prob`, `stage_uncertainty`, `model_version`, `inference_source`, `confidence_label`, and `is_mock_inference`.
- **Reason:** Expected value alone can hide bimodal distributions; reporting `stage_uncertainty` and `top_class_prob` keeps predictions honest and inspectable.

### 4. `LightingNormalizer` Highlight Preservation (2026-12-01)
- **Decision:** Add `preserve_highlights=True` to `vision/normalizer.py` (`effective_target = max(target_gray_val, mean_luma)`).
- **Reason:** GATE 1 domain-shift testing showed `target_gray_val=128.0` dimmed white tray pixels below `V=0.88` when the `REF` crop included bright background, causing the RF foreground mask `~((v > 0.88) & (s < 0.15))` to stop filtering white trays (`fg_fraction=1.0`). Preserving highlights keeps white tray backgrounds masked cleanly (`fg_fraction < 0.50`) while still neutralizing warm/cool color casts. (Physical rig assumption: use a white/light-matte tray surface.)

### 5. Real Vision Inference in `/api/simulation/step` (2026-12-01)
- **Decision:** Run `vision_classifier.classify_image()` live during simulation steps, memoized per `(frame_path, model_version)`, preferring held-out frames from `vision/models/split_manifest.json` (`frame_in_training_set=False`), and applying per-batch EMA (`alpha=0.6`) + monotonic floor (`tolerance=0.3`) while keeping `ripeness_stage_raw`. Fall back to `image_replay.get_stage_for_time()` with `inference_source="dataset_label"` when a frame is missing.
- **Reason:** Eliminates training-set leakage in demos, avoids recomputation at 10x/100x playback speeds, and prevents ranking jitter without hiding raw classifier outputs.

### 6. Missing-Signal Weight Renormalization & Null `days_left` (2026-12-01)
- **Decision:** Make all inputs to `fusion.predict_batch_shelf_life()` optional, never fabricate default sensor/stage values when missing, renormalize active weights, attach `assessment_completeness`, and allow `predicted_rsl_days` / `days_left` to be `null` (sorting last and rendering `"Waiting for data"` in the UI).
- **Reason:** Prevents fabricated defaults from disguising missing sensors or camera data as normal storage conditions.

### 7. Dual Staleness Thresholds & Source Clocks (2026-12-01)
- **Decision:** Track `telemetry_is_stale` (`> 1800s` / 30 min), `vision_is_stale` (`> 14400s` / 4 h), and combined `is_stale` using each source's own clock (wall-clock for `live`, `sensor_sim.simulated_time` for `simulated`, playback time for `recorded` so recorded playback is never reported stale).
- **Reason:** Telemetry (~1 min cadence) and camera uploads (~1–3 h cadence) have different cadences, and playback/simulation must not be falsely flagged stale against wall-clock time.

### 8. Chilling Injury Stress Below 12°C (2026-12-01)
- **Decision:** Apply a chilling-injury stress multiplier in `backend/fusion.py` when `temp_c < 12.0°C` (`CHILLING_THRESHOLD_C = 12.0`, `CHILLING_SLOPE_PER_DEG_C = 0.25`, `CHILLING_MAX_MULTIPLIER = 2.0`), without altering the dashboard's `15–40°C` simulation slider.
- **Reason:** Models physiological Cavendish cold damage below `12°C` instead of extrapolating $Q_{10}$ indefinitely downward.
- **Team Verification Note:** Constants are marked **literature-based assumption, not fitted to our data** in `backend/config.py` and **must be verified by the team against a primary post-harvest physiology source** before final submission.

### 9. Dynamic Shared Ambient Gas Baseline (`Rs / R0`) (2026-12-01)
- **Decision:** Replace the static `45000` Ω constant with a shared ambient median baseline computed after skipping `GAS_BURN_IN_SKIP_READINGS=2` heater warm-up readings over a `GAS_BASELINE_WINDOW_READINGS=5` window, stored in `GasBaselineState`, with `POST /api/gas-baseline/reset`, verified downward resistance sign convention as VOCs rise, and API `air_quality` mapped strictly to `Normal | Rising | High`.
- **Reason:** Accounts for BME680 heater burn-in drift and sensor-to-sensor baseline variance while avoiding uncalibrated chemical claims or alarming user-facing terms.

### 10. Server-Side Provenance, Input Bounds, MQTT Rejection & CSV Export (2026-12-01)
- **Decision:** Enforce `source` server-side by route (`/api/telemetry`, `/api/telemetry/physical`, `/api/telemetry/simulated`), protect `recorded` batches against device-route overwrites (`409 Conflict`), gate optional `X-Device-Token` auth behind `ENABLE_DEVICE_TOKEN_AUTH=False`, clamp HX711 tare noise `[-20g, 0g)` to `0.0g` (rejecting `< -20g`), catch/count invalid MQTT messages in `rejected_readings` (`/api/meta`), and add chunked RFC 4180 CSV export at `GET /api/telemetry/export/csv` with `?from=&to=&source=` filters.
- **Reason:** Prevents client provenance spoofing, keeps MQTT resilient against malformed sensor packets, and provides reproducible data exports.

---

### 11. Finalized Single-Node USB Serial Hardware Rig & Sub-₹3,000 BOM (2026-12-03)
- **Decision:** Finalize the physical hardware build on **Option A (Single-Batch USB Serial Node, `esp32cam_usb_serial`)**: `1× ESP32-CAM`, `1× generic BME680` (`GPIO 13`/`14`), `1× 5 kg YZC-131 load cell + HX711` (`GPIO 16`/`12`), and a standalone USB-to-TTL adapter on UART0 (`GPIO 1`/`3`), with a **₹3,000 hard budget cap** (estimated **₹2,011 – ₹2,830**, reusing household USB cable, cardboard/white tray, and desk lamp). Make `esp32cam_usb_serial` the default PlatformIO environment while preserving `[env:esp32cam]` (Wi-Fi/MQTT 3-batch) and all multi-batch simulation/backend/core-v1 software pipelines.
- **Reason:** A single stock OV2640 lens (~60°–66° FOV) cannot comfortably cover 3 full trays without an impractical ~65–90 cm overhead mount, and wiring `B2`/`B3` load cells on `GPIO 1`/`3` conflicts with UART0 USB Serial. Focusing physical hardware on 1 live batch (`/demo/hardware`) while demonstrating multi-batch Sell-First ranking in `/demo/sim` cuts hardware cost below ₹3,000 and eliminates pin/mount/Wi-Fi failure modes at the expo.

---

### 12. Migration from BME680 to BMP280 + MQ-135 & Removal of Humidity (2026-12-11)
- **Decision:** Replace `BME680` with `BMP280` (temperature + barometric pressure over I2C `GPIO 13`/`14`) and `MQ-135` (VOC air quality on `GPIO 15` / `ADC2_CH3` via a `10 kΩ + 10 kΩ` 5V→2.5V voltage divider), and remove the humidity (`rh_pct`) signal across firmware, schemas, SQLite tables, fusion weights (`30% Temp / 25% Vision / 25% Weight / 20% MQ-135 VOC`), simulators, and UI.
- **Reason:** Actual purchased hardware comprises `ESP32-CAM`, `ESP32-CAM-MB`, `1× Load Cell + HX711`, `BMP280`, and `MQ-135`. Converting MQ-135 divided analog voltage to sensor resistance $R_s$ (`gas_res_ohm`) preserves the downward-resistance VOC convention (`Rs/R0`) in `backend/fusion.py`, while `10 kΩ + 10 kΩ` protects the 3.3V ESP32 GPIO and keeps `ADC2` in its linear range (`0–2.5V`). Keeping `esp32cam_usb_serial` (Wi-Fi OFF) avoids the ESP32 `ADC2` + Wi-Fi conflict cleanly.
