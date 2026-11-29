# SELL-FIRST — Frontend Architecture (`design-spec.md`)

A lightweight, build-free frontend using plain HTML, CSS, ES modules, GSAP 3.12.5, Lenis 1.1.13, and Three.js 0.160.0.

## Routes

- **`/` (`index.html`)** — Cinematic landing page with rainbow intro, 3D procedural banana hand, stage wheel, and pinned scroll story.
- **`/app.html#/`** — Vendor Dashboard Home (calm motion, answer-first Sell-First hero, ranked batch list, storage room strip).
- **`/app.html#/batch/:id`** — Batch detail (stage-tinted background, photo history, 3 simple 7-day charts, "How we know").
- **`/app.html#/batches`** — Batch management (Active / Sold tabs, add/edit/delete).
- **`/app.html#/alerts`** — Alerts (chronological, filter chips, sound toggle).
- **`/app.html#/sim`** (also `/demo`) — Independent Simulation Lab (time controls, environment sliders, 3D banana hand preview, virtual batches).

## Running Locally

```bash
.venv/bin/uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

- Landing Page: `http://localhost:8000/`
- Vendor Dashboard: `http://localhost:8000/app.html`
- Simulation Lab (Demo): `http://localhost:8000/app.html#/sim`

## Switching Between Mock Data & Real Backend

By default, `dashboard/js/api.js` uses `MOCK_STORE` (`dashboard/js/mockData.js`).
To point at the live FastAPI backend, run in the browser console:
```js
localStorage.setItem("sellfirst_use_live_api", "true");
location.reload();
```
