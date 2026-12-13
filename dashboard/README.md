# SELL-FIRST — Frontend Architecture (`ARCHITECTURE_PLAN.md`)

A lightweight, build-free frontend using plain HTML, CSS, ES modules, GSAP 3.12.5, Lenis 1.1.13, Chart.js, and Three.js 0.160.0, wrapped in centralized zone-isolated layout shells (`backend/layout_shells.py` + `dashboard/shared/layout_shell.js`).

## Zones & Routes

### Zone 1 — Public / Landing & Core Auth Entry
- **`/` (`index.html`)** — Cinematic landing page with rainbow intro, 3D procedural banana hand, stage wheel, pinned scroll story, and links to `/demo/hardware`, `/demo/sim`, and `/login` (zero backend/hardware calls).
- **`/login` (`login.html`)** — Vendor Sign In & Registration portal (`/api/v1/auth/*`), redirecting authenticated vendors to `/app`.

### Zone 2 — Demo Sandbox (Isolated 2-Mode Switcher)
- **`/demo/hardware` (`demo_hardware.html`)** — Section A: Live Hardware Spoilage Tester (single-batch USB Serial + virtual input, pure in-memory session via `/api/demo/hardware/*`).
- **`/demo/sim` (`demo_sim.html`, `/demo` redirects here)** — Section B: Accelerated Multi-Batch Simulation (`data/sim_replay.db` via `/api/demo/sim/*`).

### Zone 3 — Authenticated Core Product (`/app`, `/app.html` redirects 302 → `/app`)
- **`/app#/`** — Vendor Dashboard Home (ranked batch urgency, storage room strip, inline batch detail).
- **`/app#/batch/:id`** — Batch detail (photo history, 7-day charts, "How we know").
- **`/app#/batches`** — Batch management (Active / Sold tabs, add/edit/delete).
- **`/app#/alerts`** — Alerts (chronological, filter chips, sound toggle).
- **`/app#/settings`** — Email alert rules (immediate + daily digest) & `X-Device-Token` rotation.

## Running Locally

```bash
.venv/bin/uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```
