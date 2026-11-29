# Post-Harvest Spoilage Prediction & Sell-First Advisor

A smart agriculture IoT & vision edge prototype that monitors stored banana batches, predicts remaining shelf life (in days), ranks batches by spoilage urgency, and provides plain-language **"Sell-First" recommendations** to minimize post-harvest loss.

---

## System Architecture Highlights
- **Edge Node:** Single ESP32-CAM monitoring ambient temperature, relative humidity, and gas resistance (BME680), coupled with per-batch load cells (HX711) and a wide-angle overhead camera.
- **Server:** Centralized laptop running FastAPI, Mosquitto MQTT broker, SQLite database, MobileNet ripeness classifier, and mathematical shelf-life fusion heuristic.
- **Dual-Track Exhibition Mode:**
  1. **Recorded Field Run:** Multi-day historical run on real banana batches for proof of hardware operation.
  2. **Interactive Simulation Mode:** Digital twin allowing live adjustment of temperature, humidity, and time scrubbing to demo on-demand re-ranking to judges.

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
