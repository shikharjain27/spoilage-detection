"""FastAPI router for Section A — Live Hardware Spoilage Tester (`/api/demo/hardware/*`).

Operates exclusively on `hardware_session_store` (pure in-memory state) and never
writes to `data/spoilage.db` or `data/sim_replay.db`.
"""

import json
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.demo_hw_store import hardware_session_store
from vision.classifier import BananaRipenessClassifier

router = APIRouter(tags=["Demo Section A: Live Hardware Tester"])

_vision_classifier = BananaRipenessClassifier()


class HardwareWSManager:
    """Dedicated WebSocket manager for Section A (isolated from Core & Section B)."""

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


hw_ws_manager = HardwareWSManager()


class HardwareTelemetryIn(BaseModel):
    """Single-batch hardware reading from USB Serial Bridge or Virtual Sensor."""

    temp_c: float = Field(..., ge=-10.0, le=60.0)
    pressure_hpa: Optional[float] = Field(None, ge=300.0, le=1100.0)
    gas_res_ohm: float = Field(..., gt=0.0)
    weight_g: float = Field(..., ge=-20.0)
    source_mode: Literal["usb_serial", "virtual_cli", "virtual_ui"] = "usb_serial"


class SerialStatusIn(BaseModel):
    """Heartbeat payload from `tools/serial_bridge.py`."""

    connected: bool
    port: Optional[str] = None
    baud: int = 115200
    parse_errors: Optional[int] = None


@router.get("/api/demo/hardware/state")
def get_hardware_state() -> Dict[str, Any]:
    """Return the current in-memory Section A single-batch test session."""
    return hardware_session_store.get_snapshot()


@router.post("/api/demo/hardware/telemetry")
async def ingest_hardware_telemetry(payload: HardwareTelemetryIn) -> Dict[str, Any]:
    """Ingest live sensor reading (BMP280 + MQ-135 + single HX711) into in-memory tester."""
    try:
        snapshot = hardware_session_store.record_telemetry(
            temp_c=payload.temp_c,
            pressure_hpa=payload.pressure_hpa,
            gas_res_ohm=payload.gas_res_ohm,
            weight_g=payload.weight_g,
            source_mode=payload.source_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    await hw_ws_manager.broadcast("hw_state_update", snapshot)
    return snapshot


@router.post("/api/demo/hardware/image")
async def ingest_hardware_image(
    image: UploadFile = File(...),
    source_mode: Literal["usb_serial", "virtual_cli", "virtual_ui"] = Query("usb_serial"),
) -> Dict[str, Any]:
    """Classify an uploaded or serial-captured single-batch photo in memory."""
    img_bytes = await image.read()
    if not img_bytes:
        raise HTTPException(status_code=400, detail="Empty image upload")

    try:
        snapshot = hardware_session_store.record_image(
            image_bytes=img_bytes,
            classifier=_vision_classifier,
            source_mode=source_mode,
            filename=image.filename or "frame.jpg",
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image payload: {exc}")

    await hw_ws_manager.broadcast("hw_state_update", snapshot)
    return snapshot


@router.post("/api/demo/hardware/status")
async def update_serial_link_status(status: SerialStatusIn) -> Dict[str, Any]:
    """Receive USB Serial bridge link status updates."""
    updated = hardware_session_store.update_serial_status(
        connected=status.connected,
        port=status.port,
        baud=status.baud,
        parse_errors=status.parse_errors,
    )
    await hw_ws_manager.broadcast("hw_serial_status", updated)
    return {"status": "ok", "serial_status": updated}


@router.post("/api/demo/hardware/reset")
async def reset_hardware_session() -> Dict[str, Any]:
    """Reset the in-memory Section A test session."""
    snapshot = hardware_session_store.reset()
    await hw_ws_manager.broadcast("hw_state_update", snapshot)
    return snapshot


@router.get("/api/demo/hardware/image/latest")
def get_latest_hardware_image():
    """Serve the latest captured or uploaded Section A image."""
    img_path = hardware_session_store.get_latest_image_path()
    if not img_path:
        raise HTTPException(status_code=404, detail="No image captured in current session")
    return FileResponse(img_path)


@router.websocket("/ws/demo/hardware")
async def hardware_ws_endpoint(websocket: WebSocket) -> None:
    """Real-time WebSocket stream exclusively for Section A."""
    await hw_ws_manager.connect(websocket)
    try:
        await websocket.send_text(
            json.dumps({"event": "hw_state_update", "data": hardware_session_store.get_snapshot()})
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hw_ws_manager.disconnect(websocket)
