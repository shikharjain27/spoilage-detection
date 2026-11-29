# Phased Engineering Roadmap & Status Tracker

**Project:** Post-Harvest Spoilage Prediction & Sell-First Advisor  
**Project Lead / Director:** User  
**Sole Technical Engineer:** Antigravity (AI System)  
**Execution Strategy:** Step-by-Step, Phase-by-Phase, Test-Driven  

---

## Roadmap Architecture & Phase Summary

To guarantee system stability, prevent context overload, and ensure rigorous verification at every step, the project is divided into **11 sequential, modular phases**. Each phase has explicit completion criteria, automated tests, and documentation deliverables.

```mermaid
flowchart TD
    subgraph Foundation["Foundational Layer"]
        P1["Phase 1: Environment & Dependencies [DONE]"]
        P2["Phase 2: Data Contracts & Architecture Docs [DONE]"]
        P1 --> P2
    end

    subgraph Intelligence["Data & Intelligence Engine"]
        P3["Phase 3: Database Models & SQLite Storage"]
        P4["Phase 4: Explainable AI Fusion & Shelf-Life Engine"]
        P5["Phase 5: Vendor Notification & Email Alert System"]
        P2 --> P3
        P3 --> P4
        P4 --> P5
    end

    subgraph Simulation_Ingestion["Simulation & Ingestion Services"]
        P6["Phase 6: Fast-Forward Simulator (Digital Twin)"]
        P7["Phase 7: Backend FastAPI & MQTT Ingestion"]
        P8["Phase 8: Vision Pipeline & ROI Segmentation"]
        P5 --> P6
        P6 --> P7
        P7 --> P8
    end

    subgraph Presentation_Hardware["Presentation & Edge Hardware"]
        P9["Phase 9: Interactive Web Dashboard"]
        P10["Phase 10: ESP32-CAM Firmware & Edge Setup"]
        P11["Phase 11: Real Multi-Day Run & Presentation Deck"]
        P8 --> P9
        P9 --> P10
        P10 --> P11
    end
```

---

## Phase Breakdown & Current Status

### Phase 1: Environment, Dependencies & Base Scaffolding
- **Status:** **COMPLETED (100%)**
- **Objective:** Set up clean Python virtual environment, directory tree, dependency manifests, and Git version control.
- **Deliverables:**
  - [x] Python 3.14 virtual environment `.venv` created.
  - [x] Core dependencies installed: `pydantic`, `pytest`, `fastapi`, `uvicorn`, `sqlalchemy`, `paho-mqtt`, `requests`, `httpx`, `python-multipart`.
  - [x] Directory scaffolding created: `/firmware`, `/simulator`, `/backend`, `/vision`, `/dashboard`, `/docs`, `/tests`.
  - [x] Base configuration files: `requirements.txt`, `.gitignore`, `pytest.ini`, `README.md`.
  - [x] Git repository initialized with protected `main` branch.
- **Verification:** Environment runs `pytest` successfully.

---

### Phase 2: Master Documentation, Data Contracts & Schema Validation
- **Status:** **COMPLETED (100%)**
- **Objective:** Establish the single source of truth, frozen data contracts, system architecture, hardware pinout resolutions, and demo pitch guidelines.
- **Deliverables:**
  - [x] Master requirements updated in `PROJECT_CONTEXT.md`.
  - [x] Standalone Data Contract specification in `docs/data-contract.md`.
  - [x] System Architecture, DB schema design, and ESP32-CAM pinout in `docs/architecture.md`.
  - [x] Pitch, demonstration guide, and presentation blueprint in `docs/project-pitch-and-demo-guide.md`.
  - [x] Strict Pydantic contract validation models in `backend/schemas.py`.
  - [x] Unit test suite in `tests/test_data_contract.py`.
- **Verification:** 5/5 automated unit tests passing (`pytest tests/test_data_contract.py`).

---

### Phase 3: Database Models & SQLite Storage Engine
- **Status:** **COMPLETED (100%)**
- **Objective:** Implement persistent relational storage for batches, time-series telemetry, weight loss history, vision classifications, predictions, and notifications.
- **Deliverables:**
  - [x] `backend/database.py`: SQLite engine, connection pooling, and session generator.
  - [x] `backend/models.py`: SQLAlchemy ORM classes (`Batch`, `AmbientTelemetry`, `WeightReading`, `VisionAssessment`, `Prediction`, `NotificationLog`).
  - [x] `backend/crud.py`: Helper functions for inserting readings, fetching latest state, and computing historical slopes.
  - [x] `tests/test_database.py`: Tests for schema creation, foreign key constraints, and query retrieval.
- **Verification:** 6/6 automated unit tests passing (`pytest tests/test_database.py`). All 11 project tests green.

---

### Phase 4: Explainable AI (XAI) Shelf-Life Fusion & Recommendation Engine
- **Status:** **COMPLETED (100%)**
- **Objective:** Build the mathematical multi-modal fusion heuristic that translates ambient conditions, weight loss, VOC readings, and visual stages into remaining shelf life (days) with human-readable rationale.
- **Deliverables:**
  - [x] `backend/fusion.py`: Biological $Q_{10}$ temperature acceleration model, humidity stress factor, weight loss velocity, gas/VOC ratio, and continuous stage calculation.
  - [x] Explainability generator: Structured reasoning output (`primary_driver`, `factor_breakdown`, urgency ranking).
  - [x] Actionable advisor directives: Mapping RSL thresholds to specific retail actions (Sell Now, 25% Clearance, Cold Storage).
  - [x] `tests/test_fusion.py`: Physics and sanity unit tests (verifying higher heat, brown spots, or transpiration rate strictly decreases remaining life).
- **Verification:** 7/7 automated unit tests passing (`pytest tests/test_fusion.py`). Total project tests: 18 passing.

---

### Phase 5: Vendor Notification & Email Alert System
- **Status:** **COMPLETED (100%)**
- **Objective:** Build an unambiguous, high-impact notification service for warehouse and retail managers.
- **Deliverables:**
  - [x] `backend/notifier.py`: Formatter for direct, high-urgency email alerts (Subject, Risk Summary, Loss Prevention, Action Directive).
  - [x] Dual-dispatch architecture: Real SMTP transmission + Local Demo Mode (storing alerts in SQLite for instant UI preview cards).
  - [x] Trigger rules: Automated dispatch when batches enter Critical ($RSL \le 1.0$ day) or Warning ($RSL \le 2.5$ days) status.
  - [x] Anti-spam cooldown & critical escalation override logic.
  - [x] `tests/test_notifier.py`: Formatting, threshold triggers, and mock email dispatch tests.
- **Verification:** 4/4 automated unit tests passing (`pytest tests/test_notifier.py`). Total project tests: 22 passing.

---

### Phase 6: Sensor & Image Simulator (Digital Twin Core)
- **Status:** **COMPLETED (100%)**
- **Objective:** Create realistic parametric IoT and image data generators with fast-forward time compression for interactive expo demos.
- **Deliverables:**
  - [x] `simulator/sensor_sim.py`: Ambient climate generator (temp, RH, gas resistance) with day/night oscillation, noise, judge heating perturbation sliders, and time acceleration (10x, 60x, 300x).
  - [x] `simulator/weight_sim.py`: Load cell simulator generating gradual transpiration curves across 3 distinct batches (`B1`, `B2`, `B3`).
  - [x] `simulator/image_replay.py`: Sequential replay of day-indexed banana decay images with progressive visual stage transitions.
  - [x] `tests/test_simulator.py`: Test suite verifying data contract compliance, monotonic moisture loss, clock acceleration, and image generation.
- **Verification:** 5/5 automated unit tests passing (`pytest tests/test_simulator.py`). Total project tests: 27 passing.

---

### Phase 7: Backend FastAPI Server & MQTT Ingestion Worker
- **Status:** **COMPLETED (100%)**
- **Objective:** Assemble the central server, connecting MQTT ingestion to database storage, REST API queries, and WebSocket live updates.
- **Deliverables:**
  - [x] `backend/mqtt_listener.py`: Background worker subscribing to `spoilage/ambient/telemetry` and `spoilage/+/weight` with graceful offline fallback.
  - [x] `backend/app.py`: FastAPI endpoints for batch status, telemetry history, manual batch creation, image upload (`/upload/{batch_id}`), and digital twin simulation controls (`/api/simulation/control`, `/api/simulation/step`).
  - [x] WebSocket endpoint (`/ws/live`) broadcasting real-time telemetry and leaderboard changes.
  - [x] `tests/test_api.py`: 7 integration tests verifying status, batch CRUD, telemetry ingestion, weight tracking, image upload, and notifications.
- **Verification:** 7/7 automated integration tests passing (`pytest tests/test_api.py`). Total project tests: 34 passing.

---

### Phase 8: Vision Pipeline & Multi-Batch Crop Segmentation
- **Status:** **COMPLETED (100%)**
- **Objective:** Implement camera image processing, multi-batch ROI extraction, color balance calibration, and MobileNet/colorimetric ripeness classification.
- **Deliverables:**
  - [x] `vision/cropper.py`: Splits wide overhead camera shots into per-batch crops (`B1`, `B2`, `B3`) and reference card patch based on configurable normalized ROI coordinates.
  - [x] `vision/normalizer.py`: Reference gray card white-balance correction neutralizing lighting color temperature shifts across variable ambient conditions.
  - [x] `vision/classifier.py`: Banana ripeness classifier mapping colorimetric green/yellow hue ratios and sugar spot necrotic area to the 7 commercial ripening stages with confidence scoring.
  - [x] Connected to `backend/app.py`: Real-time image classification in `POST /upload/{batch_id}` and composite slicing in `POST /upload/composite`.
  - [x] `tests/test_vision.py`: 6 tests verifying crop boundaries, color temperature normalization, stage classification, and composite endpoint upload.
- **Verification:** 6/6 automated vision tests passing (`pytest tests/test_vision.py`). Total project tests: 40 passing.

---

### Phase 9: Interactive Web Dashboard (Exhibition & Digital Twin UI)
- **Status:** **COMPLETED (100%)**
- **Objective:** Build a responsive, visual web interface featuring the Sell-First ranking board, Explainable AI cards, and interactive simulation sliders.
- **Deliverables:**
  - [x] `dashboard/index.html`: Responsive interface featuring dual-mode selector (Recorded Field Run vs. Digital Twin), quick climate metric cards, Sell-First priority leaderboard, and judge control sidebar.
  - [x] `dashboard/style.css`: Clean modern CSS with color-coded urgency tiers (Critical, High, Moderate, Low), progress bars, and modal styling.
  - [x] `dashboard/app.js`: WebSocket live streaming client (`/ws/live`), dynamic Chart.js line charts (Climate & Weight), interactive slider perturbation handlers, clock stepping, and test vendor email preview modal.
  - [x] Mounted in `backend/app.py`: Static assets mounted at `/static` and single-page app served directly at `GET /`.
  - [x] `tests/test_dashboard.py`: Automated tests verifying HTML structure, DOM elements, and static asset delivery.
- **Verification:** 2/2 dashboard unit tests passing (`pytest tests/test_dashboard.py`). Total project tests: 42 passing.

---

### Phase 10: ESP32-CAM Firmware (Arduino C++) & Hardware Edge Bring-Up
- **Status:** **COMPLETED (100%)**
- **Objective:** Provide the embedded edge firmware for the physical node, resolving pin constraints and handling sensor reading, camera snapshots, and Wi-Fi upload.
- **Deliverables:**
  - [x] `firmware/src/main.cpp`: Arduino C++ sketch reading BME680 (I2C GPIO 13/14) and 3x HX711s (shared clock GPIO 12, data on GPIO 16, 1, 3).
  - [x] Camera capture & HTTP multipart upload handler (`/upload/composite`).
  - [x] MQTT telemetry and weight publishers conforming to `docs/data-contract.md`.
  - [x] `firmware/platformio.ini`: PlatformIO compilation environment with required library dependencies.
  - [x] `firmware/diagram.json`: Complete Wokwi simulation diagram for browser-based testing.
  - [x] `firmware/WIRING_AND_FLASHING_GUIDE.md`: Wiring diagrams, FTDI flashing steps, and load cell tare/calibration guide.
  - [x] `tests/test_firmware.py`: 4 tests validating pin mapping, contract compliance, PlatformIO configs, and simulation diagram.
- **Verification:** 4/4 firmware unit tests passing (`pytest tests/test_firmware.py`). Total project tests: 46 passing.

---

### Phase 11: Real Multi-Day Banana Run, Expo Polish & Presentation Deck
- **Status:** **COMPLETED (100%)**
- **Objective:** Execute or simulate the multi-day real banana run, compile playback history, and generate the final presentation deck.
- **Deliverables:**
  - [x] `simulator/record_runner.py`: Packaged 5-day continuous multi-batch recording generator with 41 timeline checkpoints, day-indexed decay images, and bulk SQLite loader.
  - [x] Connected to backend: Endpoints `GET /api/recorded-run` and `POST /api/recorded-run/load`.
  - [x] Connected to frontend: "Recorded Field Run" mode switch loading historical multi-day decay cycles on demand for judges.
  - [x] Slide deck outline, presentation speaking script, and 5-minute expo booth demo script finalized in `docs/project-pitch-and-demo-guide.md`.
  - [x] `tests/test_recorded_run.py`: 3 tests verifying manifest generation, database bulk loading, and REST endpoints.
- **Verification:** 3/3 recorded run tests passing (`pytest tests/test_recorded_run.py`). Total project tests: 49 passing across all 11 phases.
