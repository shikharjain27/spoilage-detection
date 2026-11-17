# System Architecture Specification

**Project:** Post-Harvest Spoilage Prediction & Sell-First Advisor  
**Author:** Antigravity (Sole Engineer)  
**Supervisor:** Project Lead / User  

---

## 1. System Overview

The system is a hybrid IoT edge and edge-server platform designed to monitor stored banana batches, estimate remaining shelf life (RSL), rank batches by spoilage urgency, and provide actionable "Sell-First" recommendations.

```mermaid
flowchart TD
    subgraph Hardware_Node["Physical Hardware Node (ESP32-CAM)"]
        BME[BME680 - Ambient Temp, RH, Gas]
        HX1[Load Cell 1 + HX711]
        HX2[Load Cell 2 + HX711]
        HX3[Load Cell 3 + HX711]
        CAM[OV2640 Wide Camera]
        ESP[ESP32-CAM MCU]

        BME -->|I2C: GPIO 13, 14| ESP
        HX1 -->|Data: GPIO 16, Clock: GPIO 12| ESP
        HX2 -->|Data: GPIO 1, Clock: GPIO 12| ESP
        HX3 -->|Data: GPIO 3, Clock: GPIO 12| ESP
        CAM -->|DVP Bus| ESP
    end

    subgraph Simulation_Engine["Simulation Engine (Digital Twin)"]
        SimTelemetry[Parametric Telemetry Generator]
        SimReplay[Dataset Image Replay Engine]
    end

    subgraph Transport_Layer["Transport Layer"]
        Mosquitto["MQTT Broker (Mosquitto :1883)"]
        HTTPUpload["FastAPI HTTP /upload Endpoint"]
    end

    subgraph Server_Backend["Server Backend (Laptop)"]
        MQTTSub[MQTT Background Ingestion Worker]
        SQLite[(SQLite Database)]
        ImageCropper[Multi-Batch ROI Cropper]
        VisionModel[MobileNet Ripeness Classifier]
        FusionEngine[Shelf-Life Fusion Heuristic]
        RankingAdvisor[Sell-First Priority & Recommendation Engine]
        API[FastAPI REST & WebSocket Server]
    end

    subgraph Presentation_Layer["User Interface"]
        LiveDash["Recorded Field Run Dashboard"]
        SimDash["Interactive Simulation Dashboard (Sliders & Scrubbing)"]
    end

    ESP -->|MQTT Telemetry & Weight| Mosquitto
    ESP -->|HTTP POST Composite Image| HTTPUpload
    SimTelemetry -->|MQTT Telemetry & Weight| Mosquitto
    SimReplay -->|HTTP POST Image| HTTPUpload

    Mosquitto --> MQTTSub
    MQTTSub --> SQLite

    HTTPUpload --> ImageCropper
    ImageCropper --> VisionModel
    VisionModel --> SQLite

    SQLite --> FusionEngine
    FusionEngine --> RankingAdvisor
    RankingAdvisor --> SQLite

    SQLite --> API
    API --> LiveDash
    API --> SimDash
```

---

## 2. Hardware Edge Pinout & Wiring Blueprint

The ESP32-CAM (AI-Thinker module) has extreme pin constraints because the OV2640 camera and micro-SD card consume almost all GPIOs. The following wiring design resolves these pin conflicts cleanly:

### 2.1 Pin Assignment Table

| Pin | Function | Connected Component | Notes |
|---|---|---|---|
| **GPIO 14** | I2C SCL | BME680 SCL | Pull-up resistor (4.7k$\Omega$) to 3.3V |
| **GPIO 13** | I2C SDA | BME680 SDA | Pull-up resistor (4.7k$\Omega$) to 3.3V |
| **GPIO 12** | Shared Clock (SCK) | HX711 #1, #2, #3 SCK | Shared SCK clock line drives all HX711s in sync |
| **GPIO 16** | Data (DOUT) | HX711 #1 DOUT (Batch 1) | Free GPIO on ESP32-CAM |
| **GPIO 1 (U0TXD)** | Data (DOUT) | HX711 #2 DOUT (Batch 2) | Configured as input after boot/flashing |
| **GPIO 3 (U0RXD)** | Data (DOUT) | HX711 #3 DOUT (Batch 3) | Configured as input after boot/flashing |
| **GPIO 4** | Onboard Flash / Ring | Transistor switch for LED Ring | Optional; can also run LED ring on constant 5V |
| **5V / GND** | Power | Power Rail | Supply via external regulated 5V 2A power adapter |

> [!IMPORTANT]
> **Flashing vs. Runtime Mode**: Because GPIO 1 and 3 are serial TX/RX, disconnect HX711 #2 and #3 data lines while uploading code via the FTDI/USB-to-UART adapter. Once firmware is flashed, reconnect them for normal runtime.

---

## 3. Database Schema (SQLite / SQLAlchemy)

The database schema manages batch metadata, time-series telemetry, load cell readings, vision outputs, and calculated recommendations.

```mermaid
erDiagram
    BATCHES ||--o{ AMBIENT_TELEMETRY : observes
    BATCHES ||--o{ WEIGHT_READINGS : has
    BATCHES ||--o{ VISION_ASSESSMENTS : captures
    BATCHES ||--o{ PREDICTIONS : produces

    BATCHES {
        string id PK "e.g. B1, B2"
        string name "Batch Name / Variety"
        float initial_weight_g
        string source_type "live | simulated | recorded"
        string status "active | sold | discarded"
        datetime created_at
    }

    AMBIENT_TELEMETRY {
        int id PK
        datetime ts
        float temp_c
        float rh_pct
        float gas_res_ohm
        float co2_ppm "Optional / simulated"
    }

    WEIGHT_READINGS {
        int id PK
        string batch_id FK
        datetime ts
        float weight_g
        float weight_loss_pct
    }

    VISION_ASSESSMENTS {
        int id PK
        string batch_id FK
        datetime ts
        string image_path
        int ripeness_stage "1 (Green) to 7 (Decayed)"
        float confidence
        float brown_spot_ratio
    }

    PREDICTIONS {
        int id PK
        string batch_id FK
        datetime ts
        float predicted_rsl_days
        int urgency_rank "1 = Most Urgent"
        string recommendation_code "SELL_NOW | DISCOUNT | STABLE"
        string recommendation_text
    }
```

---

## 4. Vision Pipeline & Multi-Batch Cropping

### 4.1 Banana Ripeness Rubric (7 Stages)
Following the standard commercial banana ripening chart:
1. **Stage 1 (Underripe):** All green. Very firm.
2. **Stage 2 (Light Green):** Green with hint of yellow.
3. **Stage 3 (Half Ripe):** More green than yellow.
4. **Stage 4 (Turning):** More yellow than green.
5. **Stage 5 (Firm Ripe):** Yellow with green tips. Ideal for retail shipping.
6. **Stage 6 (Fully Ripe):** All yellow. Sweet flavor, peak retail consumption.
7. **Stage 7 (Overripe / Senescent):** Yellow with brown spots or brown patches. Immediate sale or processing required.

### 4.2 Multi-Batch Region-of-Interest (ROI) Cropping
The ESP32-CAM captures a single wide 1600x1200 frame covering the shared storage shelf. A calibration configuration maps fixed pixel coordinates to batches:
- `ROI_B1`: `[ymin, xmin, ymax, xmax]` $\rightarrow$ Batch 1 crop
- `ROI_B2`: `[ymin, xmin, ymax, xmax]` $\rightarrow$ Batch 2 crop
- `ROI_B3`: `[ymin, xmin, ymax, xmax]` $\rightarrow$ Batch 3 crop
- `ROI_REF`: Reference gray card region used for automatic white-balance normalization across varying ambient lighting.

### 4.3 Model Architecture
- **Backbone:** MobileNetV2 (pretrained on ImageNet), fine-tuned on banana ripeness datasets (Mendeley, IEEE DataPort, Kaggle).
- **Output:** 7-class softmax probabilities + predicted continuous stage index:
  $$\text{Continuous Stage} = \sum_{i=1}^7 i \cdot P(\text{Stage}_i)$$

---

## 5. Remaining Shelf Life (RSL) Fusion Heuristic

Because labeled training data for end-to-end multi-modal deep learning is limited in a 1-month build, the primary prediction engine is a mathematically rigorous, physically grounded **fusion heuristic** (later calibrated with scikit-learn regression).

### 5.1 Mathematical Formulation

1. **Ripeness Deficit:**
   Remaining ripeness potential to reach the spoilage threshold ($\text{Stage}_{max} = 7$):
   $$\Delta S = \max(0.1, \; 7.0 - \text{Continuous Stage})$$

2. **Temperature Acceleration Factor ($Q_{10}$ Model):**
   Biological respiration rate doubles approximately every $10^\circ C$ above baseline reference ($T_{ref} = 20^\circ C$):
   $$f_T = 2.0^{\frac{T - 20}{10}}$$

3. **Humidity Stress Factor ($f_{RH}$):**
   Optimal storage humidity is $85\%–90\%$. Deviation accelerates decay or drying:
   $$f_{RH} = \begin{cases} 
   1.0 + 0.02 \times (RH - 90) & \text{if } RH > 90 \text{ (mold/spoilage risk)} \\
   1.0 & \text{if } 80 \le RH \le 90 \text{ (optimal)} \\
   1.0 + 0.015 \times (80 - RH) & \text{if } RH < 80 \text{ (water loss stress)}
   \end{cases}$$

4. **Moisture Transpiration Factor ($f_W$):**
   Calculated from recent weight loss rate ($\%/\text{day}$):
   $$\text{Rate}_W = \frac{W(t_0) - W(t)}{W(t_0)} \times \frac{24}{\Delta t_{\text{hours}}} \times 100$$
   $$f_W = 1.0 + 0.1 \times \max(0, \, \text{Rate}_W - 1.5)$$

5. **VOC / Ethylene Emission Factor ($f_{VOC}$):**
   BME680 gas resistance $R_{gas}$ decreases as VOCs/ethylene accumulate. Using log ratio against clean baseline $R_{base}$:
   $$f_{VOC} = \max\left(1.0, \; 1.0 + 0.5 \times \ln\left(\frac{R_{base}}{R_{gas}}\right)\right)$$

6. **Predicted Remaining Shelf Life (RSL in Days):**
   $$RSL = \frac{\Delta S}{k_{nominal} \cdot f_T \cdot f_{RH} \cdot f_W \cdot f_{VOC}}$$
   *(where $k_{nominal} \approx 0.8 \text{ stages/day}$ at $20^\circ C$ and $85\% RH$).*

---

## 6. Sell-First Recommendation Engine

The recommendation engine sorts all active batches by ascending $RSL$ and assigns an action tier:

| RSL Range | Urgency Level | Badge Color | Action Recommendation |
|---|---|---|---|
| **$RSL \le 1.0$ day** | **CRITICAL** | Red | **Sell Immediately** — Place at front counter or mark down by 40%. |
| **$1.0 < RSL \le 2.5$ days** | **HIGH** | Orange | **Priority Sale** — Move to display shelf; schedule 20% discount if unsold in 24h. |
| **$2.5 < RSL \le 4.5$ days** | **MODERATE** | Yellow | **Normal Rotation** — Maintain current storage; monitor temperature. |
| **$RSL > 4.5$ days** | **LOW / STABLE** | Green | **Hold / Store** — Stable stock; keep in cool storage. |

---

## 7. REST & WebSocket API Specification

FastAPI server runs on port `8000`:

### Endpoints
- `GET /api/status`: System health, MQTT broker connectivity, active batch count.
- `GET /api/batches`: List all batches with latest RSL, stage, weight, and urgency.
- `POST /api/batches`: Create a new batch (`id`, `name`, `initial_weight_g`, `source_type`).
- `GET /api/telemetry/latest`: Latest ambient climate readings.
- `GET /api/telemetry/history?hours=24`: Time-series ambient readings.
- `GET /api/batches/{batch_id}/history`: Batch weight loss and ripeness progression.
- `POST /upload/{batch_id}`: Multipart image upload for individual batch.
- `POST /upload/composite`: Multipart upload for wide camera shot (auto-cropped).
- `POST /api/simulation/control`: Update digital twin parameters (slider temperature, humidity, fast-forward rate).
- `GET /ws/live`: WebSocket streaming real-time telemetry and ranking changes to the dashboard.
