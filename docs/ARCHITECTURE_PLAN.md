# Architecture Plan — Strict Separation of Demonstration Suite & Core Product

**Status:** Finalized (Option A Single-Batch Hardware Rig + Strict Separation Implemented)  
**Target Codebase:** Post-Harvest Spoilage Prediction & Sell-First Advisor (`SELL-FIRST`)  
**Supersedes:** Mixed single-DB / mock-fallback coupling in `backend/app.py`, `dashboard/js/api.js`, and `dashboard/app.html`

---

## 1. Executive Summary & Core Problem Being Solved

Currently, the prototype blurs together live vendor operations, interactive simulation, and pre-recorded demo data:
1. `backend/app.py` (`lifespan`) auto-seeds simulated `B1`–`B3` batches into `data/spoilage.db` whenever the database is empty.
2. `/api/batches`, `/api/ranking`, `/api/ambient`, `/api/alerts`, and `/api/simulation/step` all read from and write to the **same** SQLite tables (`batches`, `ambient_telemetry`, `weight_readings`, `vision_assessments`, `predictions`, `notification_logs`).
3. `dashboard/js/api.js` defaults `useLiveBackend()` to `false` (unless `localStorage.sellfirst_use_live_api === "true"`), silently falling back to `window.MOCK_STORE` in `dashboard/js/mockData.js`.
4. `firmware/src/main.cpp` assumes Wi-Fi + Mosquitto MQTT + HTTP POST and assigns load cells `B2`/`B3` to `GPIO 1 (U0TXD)` and `GPIO 3 (U0RXD)`, colliding with USB Serial communication.
5. `backend/notifier.py` hardcodes `force_mock=True` at call sites and evaluates a fixed 6-hour wall-clock cooldown (`should_send_alert`), which breaks during accelerated multi-day replays and lacks vendor-configurable rules.

This architecture locks down a **hard boundary** between three independent domains that share only the pure-Python domain engines (`vision/`, `backend/fusion.py`, `backend/notifier.py` formatting/SMTP helpers):

1. **Demonstration Suite — Section A (`/demo/hardware`):** Live Hardware Spoilage Tester (single-batch, USB Serial bridge + unplugged virtual input, pure in-memory session).
2. **Demonstration Suite — Section B (`/demo/sim`):** Accelerated Multi-Batch Simulation ("End-to-End Run", raw dataset replay through live inference/fusion/ranking/alerts, isolated `data/sim_replay.db`).
3. **Actual Core Product (`/login` & `/app`):** Multi-vendor authenticated workspace backed exclusively by `data/spoilage.db` (starting 100% empty on fresh install), per-vendor scoping (`vendor_id`), configurable hybrid email alerts, and zero mock data.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    Landing["Landing Page (/)"] --> DemoA["Section A: Live Hardware Tester (/demo/hardware)"]
    Landing --> DemoB["Section B: Accelerated Simulation (/demo/sim)"]
    Landing --> Login["Vendor Login (/login)"]
    Login --> CoreApp["Core Product Dashboard (/app)"]

    subgraph SectionA ["Section A: Single-Batch Hardware Tester"]
        ESP["ESP32-CAM + BMP280 + MQ-135 + 1x HX711"] -->|"USB Serial (/dev/ttyUSB0)"| SerialBridge["Python Serial Bridge (tools/serial_bridge.py)"]
        VirtualCLI["CLI Emulator (tools/virtual_hardware_node.py)"] -->|"1 Hz HTTP POST"| ApiA["/api/demo/hardware/*"]
        VirtualUI["In-UI Virtual Sensor & Photo Drawer"] -->|"HTTP POST"| ApiA
        SerialBridge -->|"HTTP POST"| ApiA
        ApiA --> MemStore["In-Memory Session Buffer (last ~50 readings)"]
    end

    subgraph SectionB ["Section B: Accelerated Multi-Batch Replay"]
        RunPkg["Raw Run Packages (data/runs/<run_id>/)"] --> ReplayEngine["Tick-by-Tick Replay Engine"]
        ReplayEngine --> ApiB["/api/demo/sim/*"]
        ApiB --> SimDB[("Isolated SQLite (data/sim_replay.db)")]
        ApiB --> DemoInbox["In-UI Email Inbox + Optional Rate-Limited Demo SMTP"]
    end

    subgraph SharedEngines ["Shared Pure Domain Engines (Stateless)"]
        Vision["vision/classifier.py + normalizer.py"]
        Fusion["backend/fusion.py (RSL + Ranking)"]
        EmailFmt["backend/notifier.py (Templates + SMTP)"]
    end

    subgraph CoreProduct ["Actual Core Product (Multi-Vendor)"]
        HwNode["Vendor ESP32-CAM Node (X-Device-Token)"] -->|"HTTPS / MQTT"| ApiCore["/api/v1/* (JWT Cookie + vendor_id scoped)"]
        CoreApp --> ApiCore
        ApiCore --> CoreDB[("Core SQLite (data/spoilage.db - starts empty)")]
        ApiCore --> AlertWorker["Hybrid Alert Evaluator (Immediate + Daily Digest)"]
        AlertWorker --> EmailFmt
    end

    ApiA --> Vision
    ApiA --> Fusion
    ApiB --> Vision
    ApiB --> Fusion
    ApiB --> EmailFmt
    ApiCore --> Vision
    ApiCore --> Fusion
```

---

## 3. Route, API & UI Mode Separation

| Surface | URL Route | Auth Required | API Prefix | Persistence Store | Persistent Mode Indicator |
|---|---|---|---|---|---|
| **Landing Page** | `/` | No | Public static | None | Clear 3-card launcher: Live Hardware Tester, End-to-End Simulation, Vendor Login |
| **Section A (Demo)** | `/demo/hardware` | No | `/api/demo/hardware/*` & `/ws/demo/hardware` | In-memory rolling session only | `DEMO · LIVE HARDWARE TESTER (SINGLE BATCH · EPHEMERAL)` |
| **Section B (Demo)** | `/demo/sim` | No | `/api/demo/sim/*` & `/ws/demo/sim` | `data/sim_replay.db` | `DEMO · ACCELERATED SIMULATION (ISOLATED SANDBOX · NOT LIVE VENDOR DATA)` |
| **Vendor Login / Register** | `/login` | No | `/api/v1/auth/*` | `data/spoilage.db` (`vendors` table) | Branded `SELL-FIRST` Vendor Portal |
| **Core Product App** | `/app` | **Yes** (JWT HTTP-only cookie) | `/api/v1/*` & `/ws/v1/live` | `data/spoilage.db` (scoped by `vendor_id`) | Live workspace header (`LIVE WAREHOUSE · <Vendor Name>`) |

**Hard UI & Routing Rules:**
- **Completely separate HTML/JS entry points** for `/demo/hardware`, `/demo/sim`, `/login`, and `/app` so demo state can never bleed into the vendor DOM or local state.
- **`window.MOCK_STORE` (`dashboard/js/mockData.js`) is removed completely.** `/app` never falls back to synthetic sample batches when empty or offline; instead it renders an honest error banner if the API is unreachable or an empty onboarding state when a vendor has zero batches.
- Legacy `/demo` and `/app.html` either redirect cleanly (`/demo` → `/demo/sim`, `/app.html` → `/app` behind auth) or are retired cleanly once Phase 1/2 routes are active.

---

## 4. Section A — Live Hardware Spoilage Tester (Single-Batch Real-Time Input)

### 4.1 Hardware & Firmware Stack (`firmware/platformio.ini` + `firmware/src/main.cpp`)
- **Toolchain:** Keep **PlatformIO** (`espressif32`, `board = esp32cam`, `framework = arduino`) with pinned library dependencies.
- **Physical Hardware Configuration (Single-Batch Bench):**
  - **1× ESP32-CAM (AI-Thinker OV2640) + ESP32-CAM-MB**
  - **1× BMP280** on I2C (`SDA = GPIO 13`, `SCL = GPIO 14`)
  - **1× MQ-135** on ADC2 (`AO` → `10 kΩ + 10 kΩ` divider → `GPIO 15`)
  - **1× Load Cell + HX711** (`DOUT = GPIO 16`, `SCK = GPIO 12`)
  - **`GPIO 1 (U0TXD)` and `GPIO 3 (U0RXD)` remain strictly reserved for UART0 USB Serial**, eliminating the existing pin conflict with `scaleB2`/`scaleB3`.
- **USB Serial Bridge Protocol:**
  - Firmware operates in **USB Serial Bridge mode** (selectable via PlatformIO build flag `-DTRANSPORT_USB_SERIAL` so Wi-Fi/MQTT firmware remains available for Phase 2 multi-batch deployments).
  - Over UART0 (`115200` baud, or `921600` if verified stable on the USB-UART adapter), the ESP32-CAM emits newline-delimited framed JSON packets:
    - **Sensor packet (~1 Hz or configurable interval):**
      ```json
      {"type": "telemetry", "temp_c": 27.4, "pressure_hpa": 1013.2, "gas_res_ohm": 41250, "weight_g": 1043.6}
      ```
    - **Image packet (periodic or on button/serial command `CAPTURE`):**
      ```json
      {"type": "image", "encoding": "base64", "format": "jpeg", "data": "<base64_jpeg>"}
      ```
  - **Python Serial Bridge (`tools/serial_bridge.py`):**
    - Auto-detects `/dev/ttyUSB*` / `/dev/ttyACM*` (or accepts `--port /dev/ttyUSB0`), parses validated JSON frames, and `POST`s them to FastAPI:
      - `POST /api/demo/hardware/telemetry`
      - `POST /api/demo/hardware/image`
    - Reports serial connection status (`connected`, `port`, `last_packet_ts`, `parse_errors`) via `POST /api/demo/hardware/status` so the `/demo/hardware` UI shows live USB link health.

### 4.2 Unplugged Virtual-Hardware Fallbacks (Same Ingestion Pipeline)
When no ESP32-CAM is attached to `/dev/ttyUSB*`, both fallbacks target the **exact same `/api/demo/hardware/*` endpoints**:
1. **In-UI "Virtual Sensor / Upload Photo" Drawer (`/demo/hardware`):**
   - Upload any local banana image (drag-and-drop or file picker) → sends multipart JPEG to `POST /api/demo/hardware/image`.
   - Sliders / numeric inputs for **Temperature (°C)**, **Pressure (hPa)**, **Gas Resistance (Ω)**, and **Weight (g)** → sends payload to `POST /api/demo/hardware/telemetry`.
2. **CLI Hardware Emulator (`python -m tools.virtual_hardware_node`):**
   - Streams realistic 1 Hz sensor packets (with optional `--stage`, `--temp`, `--pressure`, `--image` flags) directly to `/api/demo/hardware/telemetry` and `/api/demo/hardware/image` for end-to-end terminal testing without physical hardware.

### 4.3 Evaluation & Pure In-Memory Isolation
- **Storage:** `HardwareTestSessionStore` singleton in FastAPI memory:
  - Holds `session_id`, `started_at`, `source_mode` (`"usb_serial"` | `"virtual_cli"` | `"virtual_ui"` | `"idle"`), `readings` (bounded `collections.deque(maxlen=50)`), `latest_image_b64` / temp preview path in `data/demo_hw_tmp/` (overwritten/cleaned on reset), `latest_vision`, `gas_baseline_window`, and `latest_prediction`.
  - **Zero writes to `data/spoilage.db` or `data/sim_replay.db`.**
- **Evaluation Logic:**
  - Runs `vision_classifier.classify_image()` on the latest frame.
  - Evaluates immediate spoilage via `fusion.predict_batch_shelf_life()` using the latest `(temp_c, pressure_hpa, gas_res_ohm)` and weight history (if weight loss rate is not yet available from the short session, `fusion.py`'s missing-signal renormalization omits transpiration without fabricating `0.0`).
  - Exposes `POST /api/demo/hardware/reset` to clear the rolling buffer and gas warm-up state cleanly between bench tests.

---

## 5. Section B — Accelerated Multi-Batch Simulation ("End-to-End Run")

### 5.1 Swappable Raw Run Package Format (`data/runs/<run_id>/`)
Instead of loading pre-computed predictions from `run_metadata.json`, Section B reads **raw inputs only** so any future multi-day physical hardware capture can be dropped in seamlessly:

```text
data/runs/<run_id>/
  manifest.json        # Run metadata, batch definitions (B1..B3), timeline ticks
  images/              # Real banana photos per batch & checkpoint (or composite frames)
    B1_tick_000.jpg
    B2_tick_000.jpg
    ...
```

- **Default Packaged Dataset (`data/runs/chuquimarca_5day/`):** Built from held-out test images listed in `vision/models/split_manifest.json` (zero training-set leakage from `vision/models/rf_cavendish_v1.joblib`) paired with realistic multi-day environmental & weight-loss trajectories across 3 contrasting batches (e.g., firm green, mid-turning, and fast-transpiring ripe).
- **Drop-In Swappability:** `manifest.json` stores raw sensor readings (`ts`, `temp_c`, `pressure_hpa`, `gas_res_ohm`), per-batch `weight_g`, and relative `image_file` paths—identical in shape to real hardware ingestion logs. Dropping a real captured run into `data/runs/<my_real_run>/` makes it immediately selectable in `/demo/sim`.

### 5.2 Tick-by-Tick Live Pipeline Execution
- When `/demo/sim` plays (`1x`, `5x`, `10x`, `60x` or `1 checkpoint/sec`, plus **Play / Pause / Scrub / Reset**):
  1. The replay engine advances to the next raw checkpoint in `manifest.json` (plus optional live "what-if" temperature perturbation offset if toggled).
  2. Feeds the checkpoint's ambient reading, batch weights, and **real banana photos** through the **live** `vision_classifier.classify_image()` + `apply_temporal_smoothing()`, `fusion.predict_batch_shelf_life()`, and `fusion.rank_batches()` functions.
  3. **Important UI Fix:** Batch cards and detail views in `/demo/sim` render the **actual synchronized banana ripening photos** from the replay checkpoint (served via `/api/demo/sim/runs/<run_id>/images/<file>`), replacing the static `/static/assets/banana_stage_*.svg` placeholders.

### 5.3 Isolated Persistence (`data/sim_replay.db`)
- Dedicated SQLAlchemy engine/session factory pointing to `data/sim_replay.db` (never touching `data/spoilage.db`).
- Stores the active `run_id`, `current_tick_idx`, `replay_status`, replayed telemetry/weight/vision/prediction history, and Section B's simulated notification inbox so refreshing `/demo/sim` preserves the current timeline position.
- `POST /api/demo/sim/reset` truncates `data/sim_replay.db` replay state, clears `clear_inference_memo()` if needed, resets simulated alert history, and rewinds to tick `0`.

### 5.4 Section B Email Alert Policy
- **Simulated-Clock Evaluation:** Alerts are evaluated against **simulated timeline timestamps** (`checkpoint.ts`) rather than wall-clock `datetime.now()`, so crossing `HIGH` (`RSL ≤ 2.5d`) or `CRITICAL` (`RSL ≤ 1.0d`) during a 40-second playback fires clean, deduplicated state-transition alerts as batches ripen.
- **In-UI Email Preview Inbox (Default):** Every triggered alert renders full HTML + plain-text email previews inside `/demo/sim`'s Alert Inbox panel.
- **Optional Rate-Limited Live Demo SMTP:** An explicit toggle (`"Enable Live Demo SMTP"` + recipient input) lets a presenter prove real email delivery during a live demo, **hard-capped at max 2 real SMTP dispatches per simulation run** (`live_smtp_sent_count < 2`) to guarantee no inbox flooding.

---

## 6. Core Product Boundaries (Phase 2 — Actual Vendor System)

### 6.1 Empty-by-Default Core Database (`data/spoilage.db`)
- **Remove startup auto-seeding** in `backend/app.py` (`lifespan`). `data/spoilage.db` starts **100% empty**.
- All core queries require an authenticated vendor context (`vendor_id`).

### 6.2 Multi-Vendor Data Model & Authentication (`data/spoilage.db`)
Add multi-tenant vendor isolation across the Core Product schema:

1. **`vendors` table:**
   - `id` (UUID / string primary key)
   - `email` (unique, indexed), `password_hash` (Argon2/bcrypt), `business_name`, `created_at`
   - `device_token_hash` (per-vendor credential for `X-Device-Token` ESP32-CAM / MQTT authentication, rotatable from `/app` settings)
2. **Tenant Scoping (`vendor_id` Foreign Key):**
   - `batches`: add `vendor_id` (FK → `vendors.id`), `source_type` strictly `"live"` in Core Product, composite uniqueness `(vendor_id, id)` or globally unique batch IDs scoped by `vendor_id`.
   - `ambient_telemetry`: add `vendor_id` (FK → `vendors.id`), index `(vendor_id, ts)`.
   - `gas_baseline_state`: add `vendor_id` (1 baseline row per vendor storage room).
   - `notification_logs`: add `vendor_id`.
3. **`vendor_notification_rules` table (User-Configurable with Hybrid Defaults):**
   - `vendor_id` (PK/FK → `vendors.id`)
   - `recipient_email` (defaults to `vendor.email`)
   - `immediate_alerts_enabled` (`True` by default)
   - `rsl_alert_threshold_days` (`1.0` day `CRITICAL` default; vendor-configurable e.g. `0.5`–`3.0`)
   - `cooldown_hours` (`6.0` hours default; bypasses cooldown on upward severity escalation)
   - `daily_digest_enabled` (`True` by default)
   - `daily_digest_hour_utc` (e.g., `02:30` UTC / `08:00` IST default, configurable)
   - `last_digest_sent_at` (for idempotent daily scheduling)
4. **Auth Session Transport:**
   - `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`.
   - Signed **HTTP-only, SameSite=Lax JWT cookie** for `/app` and `/api/v1/*` browser requests.
   - `X-Device-Token` header (matched against `vendors.device_token_hash`) for headless hardware ingestion (`POST /api/v1/ingest/telemetry`, `POST /api/v1/ingest/weight`, `POST /api/v1/ingest/composite`), automatically resolving `vendor_id` from the device token.

### 6.3 Core Product Email Alert Policy (Option C — Configurable Hybrid)
- **Immediate Threshold Alerts:** When a vendor's live hardware reading pushes an active batch below `rule.rsl_alert_threshold_days` (or escalates urgency), `notifier.py` dispatches a real SMTP email (`force_mock=False`) to `rule.recipient_email`, obeying `rule.cooldown_hours`.
- **Scheduled Daily Digest:** A lightweight background scheduler (running in FastAPI lifespan or APScheduler/async loop) checks active vendors whose `daily_digest_enabled` is true and local/UTC hour matches `daily_digest_hour_utc` (and not yet sent today), compiling a single ranked summary email (`SELL_NOW` → `DISCOUNT` → `HOLD`) for all active batches belonging to that `vendor_id`.

---

## 7. Phased Build Order

### Phase 1: Demonstration Suite & Architectural Decoupling
1. **Database & Startup Isolation:**
   - Remove `B1`–`B3` auto-seeding from `backend/app.py` lifespan so `data/spoilage.db` stays empty.
   - Add `backend/sim_database.py` (separate SQLAlchemy engine/session for `data/sim_replay.db`).
   - Add `backend/demo_hw_store.py` (thread-safe in-memory `HardwareTestSessionStore` for Section A).
2. **Firmware & Hardware Bridge (Section A):**
   - Update `firmware/src/main.cpp` with `-DTRANSPORT_USB_SERIAL` mode: 1× BMP280 (GPIO 13/14), 1× MQ-135 (GPIO 15 via 10k+10k divider), 1× HX711 (GPIO 16/12), OV2640 camera, UART0 (`GPIO 1/3`) reserved for USB Serial JSON + Base64 JPEG framing.
   - Create `tools/serial_bridge.py` (`/dev/ttyUSB*` → `/api/demo/hardware/*`).
   - Create `tools/virtual_hardware_node.py` (1 Hz CLI hardware emulator for unplugged testing).
3. **Section A Backend & Frontend (`/demo/hardware`):**
   - Implement `/api/demo/hardware/{telemetry,image,state,reset,status}` + `/ws/demo/hardware`.
   - Build `dashboard/demo_hardware.html` + JS controller with persistent `DEMO · LIVE HARDWARE TESTER` banner, live serial connection indicator, immediate spoilage diagnosis card, rolling ~50-reading mini-charts, and the **Virtual Sensor / Upload Photo** drawer.
4. **Section B Replay Engine & Frontend (`/demo/sim`):**
   - Create raw run package builder/loader (`simulator/run_package.py`) generating `data/runs/chuquimarca_5day/manifest.json` + real held-out photos (with zero pre-computed predictions).
   - Implement `/api/demo/sim/{runs,load,play,pause,step,scrub,control,reset,state,alert-settings}` backed by `data/sim_replay.db` + simulated-clock alert evaluator + optional rate-limited (max 2) live demo SMTP toggle.
   - Build `dashboard/demo_sim.html` + JS controller displaying real synchronized banana photos, live sell-first ranking transitions, playback controls, and in-UI Email Preview Inbox.
5. **Landing Page Update & Legacy Cleanup:**
   - Update `dashboard/index.html` (`/`) to clearly route to `/demo/hardware`, `/demo/sim`, and `/login`.
   - Remove `dashboard/js/mockData.js` silent fallback from `dashboard/js/api.js`.
6. **Phase 1 Verification:**
   - Automated pytest suite verifying zero cross-writes to `data/spoilage.db` from Section A or Section B, USB packet parsing/bridge tests, replay pipeline tests using held-out images, and simulated-clock alert rate-limiting tests.

### Phase 2: Core Product (Authenticated Multi-Vendor System)
1. **Auth & Multi-Vendor Schema Migration:**
   - Add `vendors`, `vendor_notification_rules` tables and `vendor_id` scoping to `backend/models.py` + SQLite migration helper in `backend/database.py`.
   - Implement JWT cookie auth (`/api/v1/auth/*`) and `X-Device-Token` → `vendor_id` resolution.
2. **Core API Namespace (`/api/v1/*`):**
   - Build vendor-scoped endpoints for batches, ranking, batch detail, CSV export, device token rotation, and notification rule management.
   - Scope MQTT ingestion (`spoilage/<vendor_id>/...` or device-token mapping) and `/api/v1/ingest/*` strictly to the owning `vendor_id`.
3. **Configurable Hybrid Alert Scheduler:**
   - Wire `backend/notifier.py` with `force_mock=False` for Core Product, honoring `vendor_notification_rules` (immediate threshold + daily digest).
4. **Vendor UI (`/login` & `/app`):**
   - Build `dashboard/login.html` (Sign In / Create Vendor Account).
   - Refactor `dashboard/app.html` (`/app`) to authenticate via cookie, hit `/api/v1/*` exclusively, display honest empty onboarding states (hardware pairing token + create first batch), and include a Vendor Settings modal/page for email rules & device token management.
5. **Phase 2 Verification:**
   - End-to-end pytest coverage for multi-vendor tenant isolation (Vendor A cannot see/modify Vendor B batches), device token auth, immediate + daily digest email rules, and empty-state rendering with zero `MOCK_STORE` fallback.
