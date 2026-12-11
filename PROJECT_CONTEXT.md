# Project Context — Post-Harvest Spoilage Prediction & Sell-First Advisor

**Read this file in full before writing or suggesting any code.** This is the single
source of truth for the project's scope, architecture, and conventions. If something
you're asked to do conflicts with this file, flag the conflict instead of silently
deviating from it.

---

## 1. What this project is

A low-cost prototype that monitors stored banana batches using environmental
sensing (temperature, barometric pressure, and a gas/VOC reading) plus per-batch weight and
camera-based ripeness classification, fuses these into a **predicted remaining
shelf life (in days)** per batch, ranks batches by urgency, and generates a
plain-language **"Sell-First" recommendation** — which batch should be sold,
moved, or processed first.

**Domain:** agriculture hardware + software mini project, college expo, possible
SIH follow-on.
**Execution Model:** Single project lead/supervisor (the User) overseeing Antigravity (the AI agent) as the sole engineer responsible for end-to-end architecture, implementation, simulation, vision, backend, and firmware.
**Timeline:** 1 month total.
**Budget:** hard cap of **₹3,000** for the finalized single-node hardware build (estimated **₹2,011 – ₹2,830**, reusing common household items at ₹0).

---

## 2. Hard scope decisions — do not relitigate these without flagging it

These were deliberately chosen after discussion. If a task seems to require
violating one of them, stop and flag it rather than quietly working around it.

- **Single product: banana only.** Bananas ripen/rot fast enough (days, not
  weeks) to show a full decay cycle inside the project timeline. The
  architecture is designed to be product-agnostic elsewhere (see Section 4.4),
  but the vision model, ripeness rubric, and decay-rate assumptions in this
  phase are banana-specific.
- **Single physical sensor/camera node total (single-batch USB Serial bench rig finalized).**
  The finalized physical build monitors **1 active physical batch (`B1`)** using `1× ESP32-CAM + ESP32-CAM-MB`, `1× BMP280` (I2C `GPIO 13`/`14`), `1× MQ-135` (`GPIO 15` via `10 kΩ + 10 kΩ` divider), and `1× 5 kg load cell + HX711` (`GPIO 16`/`12`), streaming over **UART0 USB Serial (`GPIO 1`/`3`)** via `tools/serial_bridge.py` to `/demo/hardware`. Humidity (`rh_pct`) has been removed from the system.
  - Multi-batch (`B1–B3`) "Sell-First" ranking, composite ROI cropping, and simulation/core-product pipelines remain active in software (`/demo/sim` and `/app`); optional multi-batch Wi-Fi/MQTT firmware (`esp32cam` env) is kept for future/scaled deployments.
  - Temperature/pressure/gas readings are **ambient, shared across batches** — don't design code that assumes per-batch climate readings.
- **No SCD40 / CO2 sensor.** Dropped for cost. Don't add CO2 fields to the
  live data contract (a `co2_ppm` field may still appear in simulated/demo
  data — see Section 6 — but do not assume live hardware provides it).
- **No on-device inference.** The ESP32-CAM only captures and uploads images.
  All vision/ML inference runs on a laptop acting as the server. Don't try to
  run a CNN on the ESP32 itself.
- **On-device firmware is simple; intelligence lives on the server.** Keep
  ESP32 code to sensor reading + upload. Fusion, ranking, and vision inference
  are server-side Python.

---

## 3. The two-track demo strategy (important — read before building the dashboard)

Banana decay takes days, so a single live in-person demo can't show the full
process on command. The project therefore has **two tracks that share the
same backend**:

1. **Recorded real-hardware run.** The single physical node runs for an
   extended period before the expo, monitoring 2–3 real banana batches
   end-to-end. This produces real sensor logs, real images, and a real
   dashboard history — presented at the expo as a playback / highlight reel,
   proof the hardware genuinely works.
2. **Interactive simulation mode.** A controllable "digital twin" layer in the
   dashboard lets a judge add virtual batches, fast-forward/scrub time, and
   nudge temperature sliders, watching the ranking and
   recommendation update live. This is what makes the demo interactive and
   repeatable on command, instead of depending on biology cooperating on the
   day.

**Key design rule: both tracks must run through the same fusion/ranking/vision
code.** Do not build two separate pipelines. The simulation controller only
substitutes *where the input data comes from* (live MQTT/HTTP vs. a dataset
replay) — everything downstream of ingestion is identical code.

**Visual asset source for simulation: real datasets, not generated images.**
Public day-indexed banana ripening datasets exist and should be used instead
of synthetic/AI-generated rot imagery — real photos are more convincing and
far less work. Good candidates to source from:
- A Mendeley dataset of ~30 individual banana samples, each in its own
  `Banana_ID_xxx` folder with images for Day 0 through Day 7 — ideal because
  its per-sample, per-day folder structure is exactly the "reference decay
  profile" shape this project needs.
- An IEEE DataPort dataset of banana images captured over 5 consecutive days
  documenting the ripeness progression (greenish-yellow → yellow → ripe →
  overripe), useful as a second independent reference profile for visual
  variety.
- Kaggle banana ripeness/quality datasets for additional training images for
  the classifier itself (not all of these are day-indexed — check structure
  before assuming you can use one for the time-series simulation).

A "virtual batch" in simulation mode = `{reference_profile_id, start_offset,
decay_speed_multiplier}`. Moving a time slider or environment slider changes
which day's image is shown (crossfade between adjacent days if needed) and
feeds a matching synthetic sensor reading into the *same* fusion model used
for live data.

**Run the real trained vision model (`RF colour-feature baseline, MobileNet as a stretch goal`) live on these real images during the
simulation**, rather than pre-scripting its output — only the time control and
environment sliders are simulated; the inference itself is real. This is both
less work and more credible.

**Label things honestly in the UI.** The dashboard (and the poster/pitch)
must clearly distinguish "Recorded field run" from "Interactive simulation."
Don't let the two blend together in a way that could be mistaken for one
continuous live feed.

---

## 4. System architecture

| Layer | Function | Key components |
|---|---|---|
| Sensing | Ambient temp/pressure/gas + batch weight | ESP32-CAM (MCU + camera), BMP280 (I2C GPIO 13/14), MQ-135 (GPIO 15 via 10k+10k divider), 1× 5 kg load cell + HX711 (GPIO 16/12) |
| Vision | Capture close-up batch shot | ESP32-CAM (OV2640), reused household desk lamp, matte-white tray/paper background |
| Transport | Move data to the server | Finalized rig: USB Serial (`GPIO 1/3` → `tools/serial_bridge.py` → HTTP POST); Optional/Core: Wi-Fi + MQTT + HTTP |
| Processing | Store, run inference, fuse, rank | Laptop: FastAPI, SQLite (+ Mosquitto for Wi-Fi/MQTT), vision model, fusion model |
| Decision & UI | Ranking + recommendation + simulation controller | Ranking service, web dashboard (`/demo/hardware`, `/demo/sim`, `/app`) |

### 4.1 Finalized Hardware Bill of Materials (Option A Single Node — Target ≤ ₹3,000)

| Component | Qty | Approx. cost (INR) | Notes |
|---|---:|---:|---|
| AI-Thinker ESP32-CAM (with OV2640) | 1 | 550–750 | MCU + camera |
| ESP32-CAM-MB USB Programmer Module | 1 | 120–180 | Flashing + live USB Serial bridge (CH340) |
| BMP280 Temperature & Pressure Breakout | 1 | 65–120 | Temp + barometric pressure (`0x76`/`0x77`, 3.3V I2C) |
| MQ-135 Air Quality / VOC Sensor Module | 1 | 110–130 | Broad VOC / NH3 / aroma sensing (`AO` via 10k+10k divider) |
| 5 kg Straight-Bar Load Cell (YZC-131) | 1 | 131–200 | Bare strain-gauge bar |
| HX711 24-bit ADC Module | 1 | 45–60 | Load cell amplifier |
| 400-pin Solderless Breadboard | 1 | 40–60 | Power/signal distribution + 10k+10k divider |
| DuPont Jumper Wires (M-M, M-F, F-F) | 1–2 packs | 50–100 | 2.54 mm header connections |
| 10 kΩ & 4.7 kΩ Resistors | 1 pack | 10–20 | 10k+10k divider for MQ-135 `AO`; 4.7k backup I2C pull-ups |
| M4 Screws, Nuts & Spacers/Washers | 4–6 pcs | 30–60 | Spaces load cell off base & top plate so bar can flex |
| Basic 25W Soldering Iron + Solder Wire | 1 | 200–350 | For soldering 4 load-cell wires to HX711 + any unsoldered headers (skip if borrowed or soldered at a local repair shop for ₹20–₹50) |
| Shipping / GST buffer | — | 100–200 | Single-supplier online order |
| **Total Estimated Cost** | | **₹2,011 – ₹2,830** | **Household reuse (₹0):** USB data cable, 5V phone charger (optional), cardboard/white tray & A4 paper, desk lamp, tape/glue |

Prices are estimates based on Indian hobbyist suppliers (Robu.in, Quartz Components) — verify live stock before ordering. **Order hardware as early as possible**; delivery lag is the single biggest schedule risk, which is also why the simulation-first approach (Section 5) exists.

### 4.2 Data contract

This is the contract both real hardware and the simulator must produce
identically. Treat this as frozen unless the whole team agrees to change it.

**Telemetry (ambient, shared) — published over MQTT, topic
`spoilage/ambient/telemetry`, roughly once a minute, aggregated server-side
into 15-minute windows:**
```json
{
  "ts": "2026-10-05T10:30:00Z",
  "temp_c": 27.4,
  "pressure_hpa": 1013.2,
  "gas_res_ohm": 41250
}
```

**Per-batch weight — published over MQTT, topic
`spoilage/<batch_id>/weight`:**
```json
{
  "batch_id": "B1",
  "ts": "2026-10-05T10:30:00Z",
  "weight_g": 1043.6
}
```

**Per-batch image — HTTP POST to `/upload/<batch_id>`, roughly every 1–3
hours during a live run, cropped server-side from the single wide shot into
per-batch regions.**

**Simulated/demo-only extension:** a simulated batch's record may carry an
optional `co2_ppm` and a `source: "simulated"` / `"recorded"` /
`"live"` field so the dashboard can label data correctly (see Section 3). Do
not add this field to real hardware firmware.

### 4.3 Prediction target

**Remaining shelf life, in days** — the number of days until a batch crosses
a team-defined "sell-by" ripeness stage on an agreed rubric. Ground-truth
labels for real batches come from the team's own time-lapse + rubric; for
simulation batches, labels come from the chosen dataset's day index.

### 4.4 What is product-specific vs. reusable (for future scope discussions only — not in current build scope)

| Component | Product-agnostic? | What would change for a new product |
|---|---|---|
| Sensor nodes, firmware, data contract | Yes | Nothing |
| Backend, database, dashboard, ranking logic | Yes | Nothing |
| Produce profile (ideal temp, decay curve, shelf-life baseline) | No | Small config change |
| Vision model | Partly | Retrain final layer of the pretrained backbone on the new fruit's images |

---

## 5. Simulation-first development approach

No one on the team has embedded hardware experience, so most software should
be built and tested **before** real sensors are connected.

- **Sensor simulator:** a Python script publishing fake telemetry/weight in
  the exact data-contract format above, with parametric decay curves plus
  noise, drift, and occasional dropouts, for multiple batches.
- **Image replay:** dataset images (Section 3) replayed through the same
  `/upload/<batch_id>` endpoint, so the vision pipeline runs end-to-end
  without the ESP32-CAM.
- **Firmware simulation:** ESP32 sensor-reading/publishing logic tested in an
  online simulator (e.g., Wokwi) before real components arrive.
- **One-signal-at-a-time hardware bring-up:** once components arrive, replace
  simulated signals one at a time (ambient sensor, then weight, then camera)
  while everything else stays simulated, so a fault is isolated to the
  newest piece.

Hardware purchasing and live testing have been pushed later in the schedule;
more of the one-month timeline is weighted toward simulation than originally
planned — this file supersedes any earlier timeline split that said otherwise.

---

## 6. Software stack

| Layer | Tools |
|---|---|
| Firmware | Arduino framework (C/C++) for ESP32-CAM; Wokwi for simulation |
| Simulator | Python (`paho-mqtt`), parametric decay curves with noise |
| Transport & storage | Mosquitto (MQTT), FastAPI, SQLite |
| Vision | Python, RF colour-feature baseline (`scikit-learn`), MobileNet as a stretch goal |
| Fusion & ranking | Python; rule-based score first, scikit-learn model second |
| Dashboard | HTML/JS + a charting library, served by FastAPI; live mode + simulation mode |
| Collaboration | Git + GitHub (see Section 9) |

---

## 7. Repository structure

```
/firmware      ESP32-CAM code (sensor reading, image capture, upload)
/simulator     Python fake-telemetry publisher + dataset image replay
/backend       FastAPI app, MQTT subscriber, DB models, fusion + ranking logic
/vision        Model training/fine-tuning scripts, inference module
/dashboard     Frontend (live mode + simulation mode)
/docs
  data-contract.md     <- Section 4.2 of this file, kept in sync
  architecture.md
PROJECT_CONTEXT.md      <- this file
requirements.txt / package-lock.json
.gitignore
```

Keep `docs/data-contract.md` and Section 4.2 of this file in sync — if one
changes, update the other in the same commit/PR.

---

## 8. Team organization & project execution

- **User (Project Lead & Director):** Oversees overall scope, provides guidance, reviews pull requests and architecture decisions, handles hardware procurement and bench/field setup.
- **Antigravity (Sole Technical Engineer):** Implements all software, firmware, simulations, data contracts, database schema, vision pipeline, fusion heuristics, APIs, tests, and web dashboard panels.
- Development follows a **simulation-first, test-driven approach** so all software layers can be run, tested, and demonstrated immediately by the project lead without waiting for hardware delivery.

---

## 9. Git / collaboration conventions

- One shared GitHub repo, `main` branch protected (PR + 1 review required to
  merge, no direct pushes).
- Branch naming: `<area>/<short-description>`, e.g. `vision/ripeness-model`,
  `backend/ranking-endpoint`, `sim/dataset-replay`.
- Every PR should be reviewable by a teammate who isn't deeply familiar with
  that specific area — keep PRs focused and include a short description of
  what changed and why.
- Don't change the data contract (Section 4.2) in a PR without calling it out
  explicitly in the PR description, since it affects every other layer.

---

## 10. Evaluation targets (prototype-level, not promises)

| Metric | How measured | Target |
|---|---|---|
| Vision stage accuracy | Accuracy on held-out images across ripeness stages | ~80%+ |
| Remaining-life error | Mean absolute error in days, held out by whole batch | ~1.5 days or better |
| Ranking correctness | Share of batch-pair comparisons where predicted order matches observed order | ~80%+ |
| End-to-end reliability | No unrecovered data gaps longer than a few hours during the live run | — |

With only a few real batches, treat these as directional targets, not
statistically strong claims — don't overstate confidence in generated
reports, slides, or code comments.

---

## 11. Known risks and fallbacks

| Risk | Fallback |
|---|---|
| Hardware delivery delayed | Keep building/testing against the simulator; demo can lean more heavily on simulation mode |
| Real banana batches decay faster/slower than expected | Stagger batch start dates; fall back on dataset images to fill visual gaps |
| Ambient-only (non-per-batch) gas/climate signal is too coarse to be useful | Lean more on weight-loss rate and vision stage as the primary per-batch signals |
| Too little labeled real data for a learned fusion model | Ship the rule-based score as primary; present the learned model as an experiment |
| Wi-Fi/connectivity issues during demo | Local hotspot; pre-recorded run as backup; simulation mode as a live fallback that needs no hardware at all |

---

## 12. Instructions specifically for AI coding agents working on this repo

- Treat Sections 2 and 4.2 (hard scope decisions, data contract) as fixed
  unless a human explicitly says they're changing. Don't "improve" the
  architecture by reintroducing a dropped component (e.g., CO2 sensing,
  per-batch nodes, on-device inference) without being asked.
- When generating sensor/simulation code, data must conform exactly to
  Section 4.2's schema — don't invent new fields or rename existing ones.
- Keep the simulation path and the live-hardware path calling into the same
  fusion/ranking/vision functions (Section 3). If a change only works for
  one path, flag it rather than quietly forking the logic.
- This is a beginner team's first collaborative coding project — prefer
  simple, well-commented, readable code over clever abstractions, and
  explain non-obvious choices in comments or PR descriptions.
- When unsure which team member a task is "for," don't assume specialization
  — see Section 8.
