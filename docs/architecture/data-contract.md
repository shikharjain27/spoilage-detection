# Data Contract Specification

This document defines the frozen data exchange formats between the sensing layer (hardware node and software simulator) and the server backend. Any changes to these formats affect all layers and must be synchronized with `PROJECT_CONTEXT.md` (§4.2).

---

## 1. Ambient Telemetry (Shared across all batches)

- **Transport:** MQTT
- **Topic:** `spoilage/ambient/telemetry`
- **Cadence:** Published roughly once per minute; aggregated server-side into 15-minute windows.
- **Payload Format:** JSON

```json
{
  "ts": "2026-10-05T10:30:00Z",
  "temp_c": 27.4,
  "pressure_hpa": 1013.2,
  "gas_res_ohm": 41250
}
```

### Fields
| Field | Type | Unit | Description |
|---|---|---|---|
| `ts` | string (ISO 8601 UTC) | — | Timestamp of sensor reading |
| `temp_c` | float | °C | Ambient temperature measured by BMP280 |
| `pressure_hpa` | float (optional) | hPa | Barometric pressure measured by BMP280 |
| `gas_res_ohm` | integer / float | Ohms ($\Omega$) | MQ-135 sensor resistance $R_s$ (lower = higher VOCs/ethylene) |

---

## 2. Per-Batch Weight

- **Transport:** MQTT
- **Topic:** `spoilage/<batch_id>/weight` (e.g. `spoilage/B1/weight`, `spoilage/B2/weight`, `spoilage/B3/weight`)
- **Cadence:** Published roughly once per minute.
- **Payload Format:** JSON

```json
{
  "batch_id": "B1",
  "ts": "2026-10-05T10:30:00Z",
  "weight_g": 1043.6
}
```

### Fields
| Field | Type | Unit | Description |
|---|---|---|---|
| `batch_id` | string | — | Identifier of the monitored batch (`B1`, `B2`, `B3`, etc.) |
| `ts` | string (ISO 8601 UTC) | — | Timestamp of load cell reading |
| `weight_g` | float | grams | Calibrated batch weight from load cell + HX711 |

---

## 3. Image Upload

- **Transport:** HTTP POST
- **Endpoint:** `POST /upload/<batch_id>` or `POST /upload/composite`
- **Cadence:** Every 1–3 hours during live runs; on demand or scrubbed during simulation.
- **Body:** `multipart/form-data` containing the image file under field `image` (JPEG format).
- **Behavior:**
  - If uploaded to `/upload/composite`, the server crops the image into predefined per-batch ROIs (`B1`, `B2`, `B3`) and submits each crop to the vision classifier.
  - If uploaded directly to `/upload/<batch_id>`, the server treats the payload as an individual pre-cropped batch image.

---

## 4. Simulated / Demo-Only Extensions

For simulation and demo replay tracks, payloads may include optional metadata fields:

```json
{
  "ts": "2026-10-05T10:30:00Z",
  "temp_c": 31.5,
  "pressure_hpa": 1012.8,
  "gas_res_ohm": 28400,
  "co2_ppm": 650,
  "source": "simulated"
}
```

- `source`: Must be one of `"live"`, `"recorded"`, or `"simulated"`.
- `co2_ppm`: Optional simulated field for judge demonstrations. **Must not be required or assumed by live hardware firmware.**

---

## 5. Server-Enforced Provenance, Validation Bounds & Additive API Fields

The core MQTT/HTTP payload keys above remain frozen. The backend enforces the following server-side hardening and additive response metadata:

- **Input Bounds:**
  - `temp_c`: `[-10.0, 60.0]` °C
  - `pressure_hpa`: `[300.0, 1100.0]` hPa (optional)
  - `gas_res_ohm`: `> 0.0` Ω
  - `weight_g`: HX711 tare noise in `[-20.0, 0.0)` g is clamped to `0.0` g and logged; `< -20.0` g is rejected (`422` on HTTP, counted in `rejected_readings` on MQTT).
- **Route-Enforced Provenance:**
  - `POST /api/telemetry` & `POST /api/telemetry/physical`: server-enforces `source = "live"` (optional `X-Device-Token` header checked when `ENABLE_DEVICE_TOKEN_AUTH=True`, default `False`).
  - `POST /api/telemetry/simulated`: server-enforces `source = "simulated"`.
  - Batches tagged `recorded` cannot be overwritten or relabelled by device/live routes (`409 Conflict` / MQTT rejection).
- **Additive Response Keys:**
  - `/api/meta`: `rejected_readings` (count of rejected invalid MQTT frames).
  - `/api/batches`, `/api/ranking`, `/api/batches/{batch_id}`: `predicted_rsl_days` / `days_left` may be `null` when no usable data exists; additive keys `assessment_completeness`, `telemetry_is_stale`, `vision_is_stale`, `is_stale`, `model_version`, `inference_source`.
  - `/upload/{batch_id}`, `/upload/composite`, `/api/simulation/step`: additive keys `model_version`, `inference_source`, `confidence_label`, `is_mock_inference`, `top_class_prob`, `stage_uncertainty`, `ripeness_stage_raw`, `frame_in_training_set`.
  - `/api/ambient` & `/api/gas-baseline` (`POST /api/gas-baseline/reset`): `baseline_ohm`, `baseline_source`, `gas_deviation_pct`, `air_quality` (`"Normal" | "Rising" | "High"`).
  - `GET /api/telemetry/export/csv`: chunked RFC 4180 CSV export supporting `?from=&to=&source=` filters.
