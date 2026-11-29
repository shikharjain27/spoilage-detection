# Sell-First Advisor — Frontend Architecture

The frontend is cleanly separated into two independent apps:

1. **Vendor Product (`/` -> `index.html`)**: Focused purely on the vendor workflow (Home, Batch Detail, Batches Manage, Alerts) with English / Hindi / Kannada (`i18n.js`) support and a single **Demo Mode** button in the top bar.
2. **Demo & Simulation Lab (`/demo` -> `demo.html`)**: Independent dual-track exhibition section (Simulation Lab + Recorded Run switcher) with time controls, virtual batches, and environment sliders.

## Running Locally

Start the FastAPI server from the repository root:
```bash
.venv/bin/uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```
- Vendor Product: `http://localhost:8000/`
- Independent Demo Section: `http://localhost:8000/demo`

## Switching Between Mock Data & Real Backend

By default, `dashboard/js/api.js` uses the seeded `MOCK_STORE` (`dashboard/js/mockData.js`) for instant responsiveness.
To point the UI at the live FastAPI backend endpoints (`/api/ranking`, `/api/batches/{id}`, `/api/ambient`, `/api/alerts`, `/api/meta`, `/api/sim/control`, `/api/sim/batches`), run in the browser console:
```js
localStorage.setItem("sellfirst_use_live_api", "true");
location.reload();
```
To switch back to mocks:
```js
localStorage.removeItem("sellfirst_use_live_api");
location.reload();
```
