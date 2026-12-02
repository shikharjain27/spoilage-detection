"""FastAPI router for Section B — Accelerated Multi-Batch Simulation (`/api/demo/sim/*`).

Operates exclusively on `data/sim_replay.db` via `get_sim_db()` and `data/runs/*`,
ensuring zero cross-contamination with Core Product `data/spoilage.db`.
"""

import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.sim_database import SimRunState, get_sim_db, init_sim_db
from simulator.run_package import (
    DEFAULT_RUN_ID,
    get_sim_snapshot,
    init_run_in_sim_db,
    list_available_runs,
    resolve_run_image_path,
    scrub_to_tick,
    step_sim_tick,
)
from vision.classifier import BananaRipenessClassifier

router = APIRouter(tags=["Demo Section B: Accelerated Simulation"])

_vision_classifier = BananaRipenessClassifier()


class SimWSManager:
    """Dedicated WebSocket manager for Section B playback updates."""

    def __init__(self) -> None:
        self.connections: List[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.connections.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.connections:
            self.connections.remove(ws)

    async def broadcast(self, event: str, data: Dict[str, Any]) -> None:
        payload = json.dumps({"event": event, "data": data})
        for ws in list(self.connections):
            try:
                await ws.send_text(payload)
            except Exception:
                self.disconnect(ws)


sim_ws_manager = SimWSManager()


class LoadRunIn(BaseModel):
    run_id: str = DEFAULT_RUN_ID


class ScrubIn(BaseModel):
    tick_idx: int = Field(..., ge=0)


class SimControlIn(BaseModel):
    temp_offset_c: Optional[float] = Field(None, ge=-15.0, le=20.0)
    rh_offset_pct: Optional[float] = Field(None, ge=-40.0, le=40.0)
    speed_multiplier: Optional[float] = Field(None, ge=1.0, le=120.0)
    status: Optional[str] = None


class SimAlertSettingsIn(BaseModel):
    live_smtp_enabled: bool = False
    demo_recipient_email: str = "vendor@demo.local"


@router.get("/api/demo/sim/runs")
def get_available_sim_runs() -> List[Dict[str, Any]]:
    """List swappable raw replay packages available in `data/runs/`."""
    return list_available_runs()


@router.get("/api/demo/sim/state")
def get_simulation_state(db: Session = Depends(get_sim_db)) -> Dict[str, Any]:
    """Return persisted Section B state from `data/sim_replay.db`, auto-initializing Tick 0 if empty."""
    init_sim_db()
    state = db.query(SimRunState).first()
    if not state:
        return init_run_in_sim_db(db, DEFAULT_RUN_ID, _vision_classifier)
    return get_sim_snapshot(db)


@router.post("/api/demo/sim/load")
async def load_sim_run(payload: LoadRunIn, db: Session = Depends(get_sim_db)) -> Dict[str, Any]:
    """Load a raw run package into `data/sim_replay.db` at Tick 0."""
    init_sim_db()
    try:
        snap = init_run_in_sim_db(db, payload.run_id, _vision_classifier)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await sim_ws_manager.broadcast("sim_state_update", snap)
    return snap


@router.post("/api/demo/sim/step")
async def step_simulation_tick(db: Session = Depends(get_sim_db)) -> Dict[str, Any]:
    """Advance the replay by 1 raw checkpoint through the live Vision/Fusion/Alert pipeline."""
    init_sim_db()
    snap = step_sim_tick(db, _vision_classifier)
    await sim_ws_manager.broadcast("sim_state_update", snap)
    return snap


@router.post("/api/demo/sim/scrub")
async def scrub_simulation(payload: ScrubIn, db: Session = Depends(get_sim_db)) -> Dict[str, Any]:
    """Scrub timeline to an arbitrary checkpoint index."""
    init_sim_db()
    snap = scrub_to_tick(db, _vision_classifier, payload.tick_idx)
    await sim_ws_manager.broadcast("sim_state_update", snap)
    return snap


@router.post("/api/demo/sim/control")
async def update_simulation_controls(
    payload: SimControlIn,
    db: Session = Depends(get_sim_db),
) -> Dict[str, Any]:
    """Update playback speed, what-if climate offsets, or play/pause state."""
    init_sim_db()
    state = db.query(SimRunState).first()
    if not state:
        init_run_in_sim_db(db, DEFAULT_RUN_ID, _vision_classifier)
        state = db.query(SimRunState).first()

    if payload.temp_offset_c is not None:
        state.temp_offset_c = float(payload.temp_offset_c)
    if payload.rh_offset_pct is not None:
        state.rh_offset_pct = float(payload.rh_offset_pct)
    if payload.speed_multiplier is not None:
        state.speed_multiplier = float(payload.speed_multiplier)
    if payload.status in ("idle", "playing", "paused", "completed"):
        state.status = payload.status
    db.commit()
    snap = get_sim_snapshot(db)
    await sim_ws_manager.broadcast("sim_state_update", snap)
    return snap


@router.post("/api/demo/sim/alert-settings")
async def update_sim_alert_settings(
    payload: SimAlertSettingsIn,
    db: Session = Depends(get_sim_db),
) -> Dict[str, Any]:
    """Configure optional rate-limited live demo SMTP delivery (max 2 per run)."""
    init_sim_db()
    state = db.query(SimRunState).first()
    if not state:
        init_run_in_sim_db(db, DEFAULT_RUN_ID, _vision_classifier)
        state = db.query(SimRunState).first()

    state.live_smtp_enabled = bool(payload.live_smtp_enabled)
    if payload.demo_recipient_email.strip():
        state.demo_recipient_email = payload.demo_recipient_email.strip()
    db.commit()
    snap = get_sim_snapshot(db)
    await sim_ws_manager.broadcast("sim_state_update", snap)
    return snap


@router.post("/api/demo/sim/reset")
async def reset_simulation(db: Session = Depends(get_sim_db)) -> Dict[str, Any]:
    """Reset `data/sim_replay.db` back to Tick 0 and reset live SMTP counter."""
    init_sim_db()
    state = db.query(SimRunState).first()
    run_id = state.run_id if state else DEFAULT_RUN_ID
    snap = init_run_in_sim_db(db, run_id, _vision_classifier, preserve_settings=False)
    await sim_ws_manager.broadcast("sim_state_update", snap)
    return snap


@router.get("/api/demo/sim/runs/{run_id}/images/{filename}")
def serve_sim_run_image(run_id: str, filename: str):
    """Serve the real banana ripening photo from `data/runs/<run_id>/images/`."""
    try:
        path = resolve_run_image_path(run_id, filename)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return FileResponse(path)


@router.websocket("/ws/demo/sim")
async def sim_ws_endpoint(websocket: WebSocket) -> None:
    """Dedicated WebSocket stream for Section B accelerated playback."""
    await sim_ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        sim_ws_manager.disconnect(websocket)
