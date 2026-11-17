# Engineering Roadmap & Milestones (Solo Engineer Track)

**Project:** Post-Harvest Spoilage Prediction & Sell-First Advisor  
**Execution:** Antigravity (Sole Engineer)  
**Supervision:** Project Lead / User  

---

## Roadmap Overview

Since development is executed by a single engineer, work proceeds in a coherent, test-driven sequence following the **simulation-first** strategy. All backend, vision, and dashboard systems are constructed and verified against high-fidelity simulated hardware before physical components are integrated.

```mermaid
flowchart LR
    P1[Phase 1: Architecture & Scaffolding] --> P2[Phase 2: Simulator & Ingestion]
    P2 --> P3[Phase 3: Backend & Database]
    P3 --> P4[Phase 4: Vision Pipeline]
    P4 --> P5[Phase 5: Fusion & Sell-First Engine]
    P5 --> P6[Phase 6: Interactive Dashboard]
    P6 --> P7[Phase 7: ESP32-CAM Firmware]
    P7 --> P8[Phase 8: Hardware Run & Expo Reel]
```

---

## Detailed Milestone Breakdown

### Phase 1: Architecture & Scaffolding (Current)
- [x] Analyze master requirements in `PROJECT_CONTEXT.md`.
- [x] Formulate technical architecture and ESP32-CAM pin allocation strategy.
- [x] Standardize data contract (`docs/data-contract.md`).
- [x] Scaffold repository structure (`/firmware`, `/simulator`, `/backend`, `/vision`, `/dashboard`, `/docs`, `/tests`).
- [x] Configure `.gitignore`, `requirements.txt`, and base documentation.

### Phase 2: Sensor & Image Simulator
- [ ] Build `simulator/sensor_sim.py` for realistic ambient telemetry (temp, RH, gas resistance) over MQTT.
- [ ] Build `simulator/weight_sim.py` simulating gradual transpiration/weight loss across 3 batches.
- [ ] Build `simulator/image_replay.py` replaying day-indexed banana decay images (Mendeley/IEEE dataset).
- [ ] Implement simulation control CLI/API (speed multiplier, environmental perturbation sliders).
- **Deliverable:** Fully functional MQTT telemetry stream and automated image replay generating data strictly conforming to the contract.

### Phase 3: Backend Services & Storage
- [ ] Define SQLAlchemy database models (`backend/models.py`) for batches, telemetry, weights, vision, and predictions.
- [ ] Implement SQLite connection manager (`backend/database.py`).
- [ ] Implement background MQTT subscriber worker (`backend/mqtt_listener.py`).
- [ ] Build FastAPI application (`backend/app.py`) with CRUD endpoints for batches, telemetry queries, and `/upload/{batch_id}`.
- **Deliverable:** Live database automatically populated with time-series data from the simulator.

### Phase 4: Vision Pipeline & Classification
- [ ] Implement `vision/cropper.py` to segment wide-angle shelf frames into per-batch ROIs.
- [ ] Implement gray reference card color-normalization utility.
- [ ] Build MobileNet transfer learning pipeline (`vision/classifier.py`) mapping banana images to 7 ripeness stages.
- [ ] Integrate real-time inference wrapper into backend upload handlers.
- **Deliverable:** Vision module classifying uploaded or replayed images with stage output and confidence score.

### Phase 5: Fusion Heuristic & Sell-First Ranking Engine
- [ ] Implement mathematical RSL engine (`backend/fusion.py`) fusing temperature ($Q_{10}$), humidity, VOC slope, weight loss rate, and vision stage.
- [ ] Implement Sell-First ranking algorithm sorting batches by urgency.
- [ ] Generate natural-language retail advisor text (e.g., "Sell immediately", "Discount 20%", "Cold store").
- **Deliverable:** Automated predictions and urgency rankings updating on every telemetry/image event.

### Phase 6: Dual-Track Web Dashboard
- [ ] Design responsive web interface (`dashboard/index.html`, `app.js`, `style.css`).
- [ ] Implement Ambient Monitoring gauges and time-series charts (Chart.js).
- [ ] Build Sell-First Advisor Leaderboard with urgency badges and remaining shelf-life countdowns.
- [ ] Implement **Interactive Digital Twin Panel**: sliders to nudge temperature/humidity and time-scrub decay.
- [ ] Implement **Recorded Field Run Mode**: playback selector for demo presentations.
- **Deliverable:** Exhibition-ready web dashboard running in browser on `http://localhost:8000`.

### Phase 7: ESP32-CAM Firmware & Hardware Bring-Up
- [ ] Write modular Arduino C++ sketch (`firmware/src/main.cpp`).
- [ ] Configure I2C bus on GPIO 13/14 for BME680 sensor readings.
- [ ] Configure shared-clock HX711 reading on GPIO 12 with data on GPIO 16, 1, 3.
- [ ] Configure OV2640 camera capture, Wi-Fi reconnection, and HTTP multipart upload.
- [ ] Test firmware logic in Wokwi simulator before physical flashing.
- **Deliverable:** Complete, compile-ready firmware with flashing instructions and circuit schematics.

### Phase 8: Field Run, Multi-Day Logging & Validation
- [ ] Bench test physical hardware with load cell calibration (grams offset).
- [ ] Execute multi-day logging run on 2–3 real banana bunches.
- [ ] Compile real-hardware history into expo playback reel.
- [ ] Prepare expo demonstration cheat-sheet and backup contingency mode.
- **Deliverable:** Validated physical prototype + fail-safe exhibition demonstration package.
