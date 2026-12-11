# Post-Harvest Spoilage Prediction & Sell-First Advisor

A smart agriculture IoT & vision edge prototype that monitors stored banana batches, predicts remaining shelf life (in days), ranks batches by spoilage urgency, and provides plain-language **"Sell-First" recommendations** to minimize post-harvest loss.

---

## System Architecture Highlights
- **Edge Node (Finalized Single-Node Build, < ₹3,000):** Single `ESP32-CAM` (+ `ESP32-CAM-MB`) monitoring ambient temperature and barometric pressure (`BMP280`, I2C `GPIO 13/14`) and VOC gas resistance (`MQ-135`, `GPIO 15` via `10 kΩ + 10 kΩ` divider), paired with **1× 5 kg load cell + HX711** (`GPIO 16/12`) and an overhead camera, streaming over **USB Serial** (`esp32cam_usb_serial` + `tools/serial_bridge.py`). *(Optional 3-batch Wi-Fi/MQTT `esp32cam` firmware is retained for multi-tray deployments.)*
- **Server:** Centralized laptop running FastAPI, SQLite (+ Mosquitto MQTT for Wi-Fi deployments), Random Forest ripeness classifier, and mathematical shelf-life fusion heuristic.
- **Dual-Track Exhibition Mode:**
  1. **Live Hardware Tester (`/demo/hardware`):** Real-time single-batch hardware bench testing over USB Serial (or virtual CLI/UI fallback).
  2. **Accelerated Multi-Batch Simulation (`/demo/sim`):** Digital twin replaying multi-day banana datasets across multiple batches (`B1–B3`) with live temperature/time controls to demo Sell-First re-ranking.

---

## Repository Structure

```
├── docs/
│   ├── architecture/
│   │   ├── architecture.md   # Detailed technical architecture, DB schema, pinouts, fusion formula
│   │   └── data-contract.md  # Frozen MQTT and HTTP telemetry contracts
│   ├── hardware/
│   │   └── wiring-and-flashing.md # ESP32-CAM pinout, FTDI flashing & load cell calibration
│   └── project/
│       ├── roadmap.md        # Solo-engineer phase-by-phase implementation plan
│       ├── walkthrough.md    # Technical verification & phase-by-phase summary
│       └── pitch-and-demo-guide.md # Presentation PPT outline & 5-min expo demo script
├── firmware/                 # ESP32-CAM C++ Arduino source code & Wokwi simulation
├── simulator/                # Parametric sensor MQTT publisher & dataset image replay
├── backend/                  # FastAPI server, SQLite models, MQTT listener & fusion engine
├── vision/                   # MobileNet transfer learning, inference service & ROI cropper
├── dashboard/                # Dual-mode web UI (Live / Recorded / Interactive Digital Twin)
├── tests/                    # Automated unit & integration tests
├── PROJECT_CONTEXT.md        # Single source of truth requirements
├── requirements.txt          # Python dependencies
└── README.md
```

---

## Quick Start (Simulation Mode)

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Consult Documentation:**
   - [System Architecture](docs/architecture/architecture.md)
   - [Data Contract](docs/architecture/data-contract.md)
   - [Hardware Wiring & Flashing](docs/hardware/wiring-and-flashing.md)
   - [Engineering Roadmap](docs/project/roadmap.md)
   - [Project Walkthrough](docs/project/walkthrough.md)
   - [Pitch & Demo Guide](docs/project/pitch-and-demo-guide.md)
