"""FastAPI Main Server Application for Post-Harvest Spoilage Prediction & Sell-First Advisor.

Provides:
- REST API for batch management, telemetry ingestion, image uploads, and queries
- Digital twin simulation controls (temperature perturbation, time acceleration)
- Real-time WebSocket streaming for the live dashboard
- Lifecycle management for SQLite initialization and MQTT background listener
"""

import asyncio
import json
import logging
import os
import shutil
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
from PIL import Image

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, Query, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from backend.layout_shells import (
    APP_ASSET_VERSION,
    DEMO_ASSET_VERSION,
    PUBLIC_ASSET_VERSION,
    render_app_header,
    render_app_nav_rail,
    render_demo_shell,
    render_page,
    render_public_shell,
)
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db, init_db, SessionLocal
from backend.sim_database import init_sim_db
from backend.routes_demo_hardware import router as demo_hardware_router
from backend.routes_demo_sim import router as demo_sim_router
from backend.routes_core_v1 import router as core_v1_router
from backend import models, crud, schemas, fusion, notifier
from backend.mqtt_listener import MQTTIngestionWorker
from simulator.sensor_sim import AmbientSensorSimulator
from simulator.weight_sim import MultiBatchWeightSimulator
from simulator.image_replay import (
    ImageReplayEngine,
    apply_temporal_smoothing,
    classify_replayed_frame,
)
from vision.classifier import BananaRipenessClassifier
from vision.cropper import MultiBatchCropper
from vision.normalizer import LightingNormalizer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backend_app")

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DASHBOARD_DIR = Path(__file__).resolve().parent.parent / "dashboard"
DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)

# Vision module instances
vision_classifier = BananaRipenessClassifier()
batch_cropper = MultiBatchCropper()
lighting_normalizer = LightingNormalizer()


class ConnectionManager:
    """Manages active WebSocket connections for real-time dashboard updates."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, data: Any):
        payload = json.dumps({"event": event_type, "data": data})
        for connection in list(self.active_connections):
            try:
                await connection.send_text(payload)
            except Exception:
                self.disconnect(connection)


ws_manager = ConnectionManager()

# Global simulator instances for digital twin simulation mode
sensor_sim = AmbientSensorSimulator(time_multiplier=60.0)
weight_sim = MultiBatchWeightSimulator()
image_replay = ImageReplayEngine()


def on_mqtt_broadcast(event_type: str, data: Any):
    """Callback from MQTT worker to broadcast data to WebSocket clients."""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.run_coroutine_threadsafe(ws_manager.broadcast(event_type, data), loop)
    except Exception:
        pass


mqtt_worker = MQTTIngestionWorker(
    broker_host=os.getenv("MQTT_HOST", "localhost"),
    broker_port=int(os.getenv("MQTT_PORT", "1883")),
    broadcast_callback=on_mqtt_broadcast,
)


async def _daily_digest_loop():
    """Periodically check for due vendor daily digest emails."""
    while True:
        try:
            db = SessionLocal()
            try:
                notifier.run_due_daily_digests(db, force_mock=False)
            finally:
                db.close()
        except Exception as exc:
            logger.warning("Daily digest check error: %s", exc)
        await asyncio.sleep(900)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    logger.info("Initializing Core SQLite database (empty by default) and isolated Sim DB...")
    init_db()
    init_sim_db()

    # Start MQTT background worker and daily digest scheduler
    mqtt_worker.start()
    digest_task = asyncio.create_task(_daily_digest_loop())

    yield

    # Shutdown
    digest_task.cancel()
    mqtt_worker.stop()
    logger.info("Server shutdown complete.")


app = FastAPI(
    title="SellFirst — Post-Harvest Spoilage Prediction & Sell-First Advisor",
    description="Intelligent multi-batch produce monitoring, remaining shelf-life estimation, and Sell-First prioritization.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_NO_CACHE_EXACT_PATHS = {"/", "/app", "/app.html", "/login", "/demo", "/demo/hardware", "/demo/sim", "/favicon.ico"}
_NO_CACHE_PREFIXES = ("/static/", "/shared/", "/assets/", "/landing/")


@app.middleware("http")
async def add_no_cache_headers(request: Request, call_next):
    """Disable aggressive browser caching on HTML, JS, CSS, and static assets."""
    response = await call_next(request)
    path = request.url.path
    content_type = (response.headers.get("content-type") or "").lower()
    if (
        path in _NO_CACHE_EXACT_PATHS
        or path.startswith(_NO_CACHE_PREFIXES)
        or content_type.startswith(("text/html", "text/css", "application/javascript", "text/javascript"))
    ):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

app.include_router(demo_hardware_router)
app.include_router(demo_sim_router)
app.include_router(core_v1_router)

# Mount static files and frontend directories
app.mount("/static", StaticFiles(directory=str(DASHBOARD_DIR)), name="static")
app.mount("/shared", StaticFiles(directory=str(DASHBOARD_DIR / "shared")), name="shared")
app.mount("/assets", StaticFiles(directory=str(DASHBOARD_DIR / "assets")), name="assets")
app.mount("/landing", StaticFiles(directory=str(DASHBOARD_DIR / "landing")), name="landing")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    """Serve the vector SellFirst SVG favicon."""
    favicon_path = DASHBOARD_DIR / "assets" / "favicon.svg"
    if not favicon_path.exists():
        raise HTTPException(status_code=404, detail="favicon.svg not found")
    return FileResponse(favicon_path, media_type="image/svg+xml")


@app.get("/", include_in_schema=False)
def serve_landing():
    """Serve the cinematic SELL-FIRST landing page."""
    return render_page(
        DASHBOARD_DIR / "index.html",
        {
            "<!-- @SHELL:PUBLIC_HEADER -->": render_public_shell("landing"),
            "@PUBLIC_ASSET_VERSION": PUBLIC_ASSET_VERSION,
        },
    )


@app.get("/login", include_in_schema=False)
def serve_login():
    """Serve the Core Product vendor login & registration portal."""
    return render_page(
        DASHBOARD_DIR / "login.html",
        {
            "<!-- @SHELL:AUTH_HEADER -->": render_public_shell("login"),
            "@PUBLIC_ASSET_VERSION": PUBLIC_ASSET_VERSION,
        },
    )


@app.get("/app", include_in_schema=False)
def serve_dashboard_app():
    """Serve the authenticated Core Product SELL-FIRST dashboard."""
    return render_page(
        DASHBOARD_DIR / "app.html",
        {
            "<!-- @SHELL:APP_HEADER -->": render_app_header(),
            "<!-- @SHELL:APP_NAV_RAIL -->": render_app_nav_rail(),
            "@APP_ASSET_VERSION": APP_ASSET_VERSION,
        },
    )


@app.get("/app.html", include_in_schema=False)
def redirect_legacy_app_html():
    """Redirect legacy /app.html to canonical /app."""
    return RedirectResponse(url="/app", status_code=302)


@app.get("/demo", include_in_schema=False)
def serve_demo():
    """Redirect /demo to the isolated Section B Accelerated Simulation."""
    return RedirectResponse(url="/demo/sim")


@app.get("/demo/hardware", include_in_schema=False)
def serve_demo_hardware():
    """Serve Section A: Live Hardware Spoilage Tester."""
    return render_page(
        DASHBOARD_DIR / "demo_hardware.html",
        {
            "<!-- @SHELL:DEMO_HEADER -->": render_demo_shell("hardware"),
            "@DEMO_ASSET_VERSION": DEMO_ASSET_VERSION,
        },
    )


@app.get("/demo/sim", include_in_schema=False)
def serve_demo_sim():
    """Serve Section B: Accelerated Multi-Batch Simulation."""
    return render_page(
        DASHBOARD_DIR / "demo_sim.html",
        {
            "<!-- @SHELL:DEMO_HEADER -->": render_demo_shell("sim"),
            "@DEMO_ASSET_VERSION": DEMO_ASSET_VERSION,
        },
    )


# --- System Status Endpoints ---

@app.get("/api/status")
def get_system_status(db: Session = Depends(get_db)):
    """Return system health, MQTT connection status, and active batch counts."""
    batches = crud.get_all_batches(db)
    latest_ambient = crud.get_latest_ambient(db)
    return {
        "status": "online",
        "mqtt_connected": mqtt_worker.is_connected,
        "active_batches_count": len([b for b in batches if b.status == "active"]),
        "latest_ambient": {
            "temp_c": latest_ambient.temp_c if latest_ambient else None,
            "pressure_hpa": latest_ambient.pressure_hpa if latest_ambient else None,
            "gas_res_ohm": latest_ambient.gas_res_ohm if latest_ambient else None,
            "ts": latest_ambient.ts if latest_ambient else None,
        },
        "simulation": {
            "time_multiplier": sensor_sim.time_multiplier,
            "temp_offset_c": sensor_sim.temp_offset_c,
            "simulated_time": sensor_sim.simulated_time,
        },
    }


# --- Batch Management Endpoints ---

def _resolve_clock_for_batch(
    batch_source_type: str,
    latest_ambient: Optional[models.AmbientTelemetry],
) -> tuple[str, Optional[datetime]]:
    """Return (data_source, reference_time) using the data source's own clock."""
    if batch_source_type == "recorded" or (latest_ambient and latest_ambient.source == "recorded"):
        return "recorded", None
    if batch_source_type == "simulated" or (latest_ambient and latest_ambient.source == "simulated"):
        return "simulated", sensor_sim.simulated_time
    return "live", datetime.now(timezone.utc)


@app.get("/api/batches")
def list_batches(status: Optional[str] = None, db: Session = Depends(get_db)):
    """List batches along with their latest weight, vision stage, and Sell-First prediction."""
    batches = crud.get_all_batches(db, status=status)
    latest_ambient = crud.get_latest_ambient(db)
    results = []

    for b in batches:
        latest_weight = crud.get_latest_weight(db, b.id)
        latest_vision = crud.get_latest_vision(db, b.id)
        loss_rate = crud.calculate_weight_loss_rate(db, b.id, hours=48.0)

        # Get latest prediction
        latest_pred = (
            db.query(models.Prediction)
            .filter(models.Prediction.batch_id == b.id)
            .order_by(models.Prediction.ts.desc())
            .first()
        )

        factor_breakdown = {}
        if latest_pred and latest_pred.factor_breakdown_json:
            try:
                factor_breakdown = json.loads(latest_pred.factor_breakdown_json)
            except Exception:
                pass

        has_vision = latest_vision is not None
        has_telemetry = latest_ambient is not None
        if has_vision and has_telemetry:
            completeness = "COMPLETE"
        elif (not has_vision) and (has_telemetry or loss_rate is not None):
            completeness = "INCOMPLETE_VISION_PENDING"
        elif has_vision and (not has_telemetry):
            completeness = "INCOMPLETE_TELEMETRY_MISSING"
        else:
            completeness = "NO_DATA_AVAILABLE"

        data_source, ref_time = _resolve_clock_for_batch(b.source_type, latest_ambient)
        staleness = fusion.evaluate_staleness(
            last_telemetry_time=latest_ambient.ts if latest_ambient else None,
            last_vision_time=latest_vision.ts if latest_vision else None,
            reference_time=ref_time,
            data_source=data_source,
        )

        results.append({
            "id": b.id,
            "name": b.name,
            "initial_weight_g": b.initial_weight_g,
            "current_weight_g": latest_weight.weight_g if latest_weight else b.initial_weight_g,
            "weight_loss_pct": latest_weight.weight_loss_pct if latest_weight else 0.0,
            "daily_loss_rate_pct": loss_rate,
            "source_type": b.source_type,
            "status": b.status,
            "ripeness_stage": latest_vision.ripeness_stage if latest_vision else None,
            "ripeness_stage_raw": (
                latest_vision.ripeness_stage_raw
                if (latest_vision and latest_vision.ripeness_stage_raw is not None)
                else (latest_vision.ripeness_stage if latest_vision else None)
            ),
            "model_version": latest_vision.model_version if latest_vision else None,
            "inference_source": latest_vision.inference_source if latest_vision else None,
            "predicted_rsl_days": latest_pred.predicted_rsl_days if latest_pred else None,
            "urgency_rank": latest_pred.urgency_rank if latest_pred else 99,
            "recommendation_code": latest_pred.recommendation_code if latest_pred else "HOLD",
            "recommendation_text": latest_pred.recommendation_text if latest_pred else "Waiting for data.",
            "primary_driver": latest_pred.primary_driver if latest_pred else "Waiting for data",
            "assessment_completeness": factor_breakdown.get("assessment_completeness", completeness),
            "telemetry_is_stale": staleness["telemetry_is_stale"],
            "vision_is_stale": staleness["vision_is_stale"],
            "is_stale": staleness["is_stale"],
            "factor_breakdown": factor_breakdown,
        })

    # Sort results by predicted_rsl_days ascending (nulls last), then urgency_rank
    results.sort(key=lambda x: (
        x["predicted_rsl_days"] is None,
        x["predicted_rsl_days"] if x["predicted_rsl_days"] is not None else float("inf"),
        x["urgency_rank"],
    ))
    return results


def _verify_optional_device_token(x_device_token: Optional[str]) -> None:
    """Enforce X-Device-Token authentication when ENABLE_DEVICE_TOKEN_AUTH is True."""
    if not settings.ENABLE_DEVICE_TOKEN_AUTH:
        return
    if not x_device_token or x_device_token != settings.DEVICE_TOKEN_SECRET:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing X-Device-Token header.",
        )


def _ensure_not_recorded_batch(db: Session, batch_id: str) -> None:
    """Protect batches tagged 'recorded' from being overwritten by device/live routes."""
    existing = crud.get_batch(db, batch_id)
    if existing and existing.source_type == "recorded":
        raise HTTPException(
            status_code=409,
            detail=f"Batch '{batch_id}' is tagged 'recorded' and cannot be overwritten or relabelled by a device route.",
        )


@app.post("/api/batches")
def create_or_update_batch(batch_data: schemas.BatchStatus, db: Session = Depends(get_db)):
    """Register or update a monitored produce batch."""
    try:
        batch = crud.create_batch(
            db=db,
            batch_id=batch_data.id,
            name=batch_data.name,
            initial_weight_g=batch_data.initial_weight_g,
            source_type=batch_data.source_type,
            protect_recorded=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"message": "Batch saved", "batch": {"id": batch.id, "name": batch.name}}


@app.get("/api/batches/{batch_id}/history")
def get_batch_history(batch_id: str, db: Session = Depends(get_db)):
    """Return historical weight readings and vision assessments for a specific batch."""
    batch = crud.get_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    weights = (
        db.query(models.WeightReading)
        .filter(models.WeightReading.batch_id == batch_id)
        .order_by(models.WeightReading.ts)
        .all()
    )

    visions = (
        db.query(models.VisionAssessment)
        .filter(models.VisionAssessment.batch_id == batch_id)
        .order_by(models.VisionAssessment.ts)
        .all()
    )

    return {
        "batch_id": batch_id,
        "weights": [
            {"ts": w.ts, "weight_g": w.weight_g, "loss_pct": w.weight_loss_pct}
            for w in weights
        ],
        "visions": [
            {"ts": v.ts, "stage": v.ripeness_stage, "confidence": v.confidence}
            for v in visions
        ],
    }


# --- Telemetry Ingestion Endpoints ---

@app.post("/api/telemetry")
async def ingest_ambient_telemetry(
    telemetry: schemas.AmbientTelemetry,
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
):
    """HTTP endpoint for live/device ambient telemetry (server-enforces source='live')."""
    _verify_optional_device_token(x_device_token)
    enforced_payload = telemetry.model_dump(mode="json")
    enforced_payload["source"] = "live"
    mqtt_worker.process_payload("spoilage/ambient/telemetry", enforced_payload, enforced_source="live")
    await ws_manager.broadcast("ambient_telemetry", enforced_payload)
    return {"status": "success", "message": "Telemetry processed", "source": "live"}


@app.post("/api/telemetry/physical")
async def ingest_physical_telemetry(
    telemetry: schemas.AmbientTelemetry,
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
):
    """Dedicated physical hardware telemetry endpoint (server-enforces source='live')."""
    _verify_optional_device_token(x_device_token)
    enforced_payload = telemetry.model_dump(mode="json")
    enforced_payload["source"] = "live"
    mqtt_worker.process_payload("spoilage/ambient/telemetry", enforced_payload, enforced_source="live")
    await ws_manager.broadcast("ambient_telemetry", enforced_payload)
    return {"status": "success", "message": "Physical telemetry processed", "source": "live"}


@app.post("/api/telemetry/simulated")
async def ingest_simulated_telemetry(
    telemetry: schemas.AmbientTelemetry,
    db: Session = Depends(get_db),
):
    """Dedicated simulated telemetry endpoint (server-enforces source='simulated')."""
    enforced_payload = telemetry.model_dump(mode="json")
    enforced_payload["source"] = "simulated"
    mqtt_worker.process_payload("spoilage/ambient/telemetry", enforced_payload, enforced_source="simulated")
    await ws_manager.broadcast("ambient_telemetry", enforced_payload)
    return {"status": "success", "message": "Simulated telemetry processed", "source": "simulated"}


@app.get("/api/telemetry/latest")
def get_latest_telemetry(db: Session = Depends(get_db)):
    """Get the most recent ambient climate measurement."""
    reading = crud.get_latest_ambient(db)
    if not reading:
        return {"message": "No telemetry recorded yet"}
    return {
        "ts": reading.ts,
        "temp_c": reading.temp_c,
        "pressure_hpa": reading.pressure_hpa,
        "gas_res_ohm": reading.gas_res_ohm,
        "co2_ppm": reading.co2_ppm,
        "source": reading.source,
    }


@app.get("/api/telemetry/history")
def get_telemetry_history(hours: float = Query(24.0, ge=0.1, le=168.0), db: Session = Depends(get_db)):
    """Get time-series ambient telemetry for line charts."""
    history = crud.get_ambient_history(db, hours=hours)
    return [
        {
            "ts": h.ts,
            "temp_c": h.temp_c,
            "pressure_hpa": h.pressure_hpa,
            "gas_res_ohm": h.gas_res_ohm,
            "co2_ppm": h.co2_ppm,
        }
        for h in history
    ]


@app.post("/api/weight")
async def ingest_weight(
    weight_data: schemas.BatchWeight,
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
):
    """HTTP endpoint to ingest per-batch load cell readings."""
    _verify_optional_device_token(x_device_token)
    _ensure_not_recorded_batch(db, weight_data.batch_id)
    payload = weight_data.model_dump(mode="json")
    mqtt_worker.process_payload(f"spoilage/{weight_data.batch_id}/weight", payload)
    await ws_manager.broadcast("batch_weight", payload)
    return {"status": "success", "message": "Weight recorded"}


# --- Image Upload Endpoints ---

@app.post("/upload/composite")
async def upload_composite_frame(
    image: UploadFile = File(...),
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
):
    """Receive a single wide-angle frame, crop into per-batch ROIs, normalize, and classify."""
    _verify_optional_device_token(x_device_token)
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    composite_dest = UPLOAD_DIR / f"composite_{timestamp_str}.jpg"

    with composite_dest.open("wb") as buffer:
        shutil.copyfileobj(image.file, buffer)

    crops_summary = {}
    with Image.open(composite_dest) as pil_img:
        crops = batch_cropper.crop_frame(pil_img)

        # 1. Compute lighting normalization gains if reference card detected
        gains = (1.0, 1.0, 1.0)
        if "REF" in crops:
            gains = lighting_normalizer.compute_gains(crops["REF"])

        # Fetch latest ambient parameters (never fabricate defaults when missing)
        latest_ambient = crud.get_latest_ambient(db)
        temp_c = latest_ambient.temp_c if latest_ambient else None
        pressure_hpa = latest_ambient.pressure_hpa if latest_ambient else None
        gas_res = latest_ambient.gas_res_ohm if latest_ambient else None
        gas_baseline = crud.get_ambient_gas_baseline(db)

        # 2. Process each batch crop
        for batch_id in ["B1", "B2", "B3"]:
            if batch_id in crops:
                existing_batch = crud.get_batch(db, batch_id)
                if existing_batch and existing_batch.source_type == "recorded":
                    continue
                norm_crop = lighting_normalizer.normalize(crops[batch_id], gains)
                crop_path = UPLOAD_DIR / f"{batch_id}_{timestamp_str}.jpg"
                norm_crop.save(crop_path, "JPEG")

                classification = vision_classifier.classify_image(norm_crop)
                stage = classification["ripeness_stage"]
                now_ts = datetime.now(timezone.utc)

                crud.log_vision_assessment(
                    db=db,
                    batch_id=batch_id,
                    ts=now_ts,
                    image_path=str(crop_path),
                    ripeness_stage=stage,
                    confidence=classification["confidence"],
                    brown_spot_ratio=classification["brown_spot_ratio"],
                    ripeness_stage_raw=stage,
                    model_version=classification.get("model_version"),
                    inference_source=classification.get("inference_source"),
                )

                loss_rate = crud.calculate_weight_loss_rate(db, batch_id, hours=48.0)
                pred = fusion.predict_batch_shelf_life(
                    batch_id=batch_id,
                    ripeness_stage=stage,
                    temp_c=temp_c,
                    pressure_hpa=pressure_hpa,
                    gas_res_ohm=gas_res,
                    daily_weight_loss_pct=loss_rate,
                    r_baseline_ohm=gas_baseline["baseline_ohm"],
                    last_telemetry_time=latest_ambient.ts if latest_ambient else None,
                    last_vision_time=now_ts,
                    data_source=existing_batch.source_type if existing_batch else "live",
                )

                crud.save_prediction(
                    db=db,
                    batch_id=batch_id,
                    ts=now_ts,
                    predicted_rsl_days=pred.predicted_rsl_days,
                    urgency_rank=pred.urgency_rank,
                    recommendation_code=pred.recommendation_code,
                    recommendation_text=pred.recommendation_text,
                    primary_driver=pred.primary_driver,
                    factor_breakdown=pred.factor_breakdown,
                )

                crops_summary[batch_id] = {
                    "stage": stage,
                    "predicted_rsl_days": pred.predicted_rsl_days,
                    "stage_label": classification["stage_label"],
                    "brown_spot_ratio": classification["brown_spot_ratio"],
                    "assessment_completeness": pred.assessment_completeness,
                    "model_version": classification.get("model_version"),
                    "inference_source": classification.get("inference_source"),
                    "confidence_label": classification.get("confidence_label"),
                    "is_mock_inference": classification.get("is_mock_inference", False),
                    "top_class_prob": classification.get("top_class_prob"),
                    "stage_uncertainty": classification.get("stage_uncertainty"),
                }

    # Re-rank batches
    batches_summary = list_batches(status="active", db=db)
    await ws_manager.broadcast("composite_processed", {
        "crops": crops_summary,
        "batches": batches_summary,
    })

    return {
        "status": "success",
        "composite_image": str(composite_dest),
        "crops_processed": crops_summary,
    }


@app.post("/upload/{batch_id}")
async def upload_batch_image(
    batch_id: str,
    image: UploadFile = File(...),
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
):
    """Receive per-batch image, save file, assess ripeness stage, and trigger re-ranking."""
    _verify_optional_device_token(x_device_token)
    _ensure_not_recorded_batch(db, batch_id)
    batch = crud.get_batch(db, batch_id)
    if not batch:
        # Create on the fly if not exists
        batch = crud.create_batch(db, batch_id, f"Batch {batch_id}", 1000.0, "live")

    # Save uploaded file
    file_ext = Path(image.filename).suffix if image.filename else ".jpg"
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_path = UPLOAD_DIR / f"{batch_id}_{timestamp_str}{file_ext}"

    with dest_path.open("wb") as buffer:
        shutil.copyfileobj(image.file, buffer)

    # Run vision classification
    try:
        with Image.open(dest_path) as pil_img:
            classification = vision_classifier.classify_image(pil_img)
            new_stage = classification["ripeness_stage"]
            confidence = classification["confidence"]
            brown_spot_ratio = classification["brown_spot_ratio"]
            model_version = classification.get("model_version")
            inference_source = classification.get("inference_source")
            confidence_label = classification.get("confidence_label")
            is_mock_inference = classification.get("is_mock_inference", False)
            top_class_prob = classification.get("top_class_prob")
            stage_uncertainty = classification.get("stage_uncertainty")
    except Exception as e:
        logger.warning("Error during image classification (%s), falling back to baseline.", e)
        new_stage = 3.0
        confidence = 0.70
        brown_spot_ratio = 0.0
        model_version = "error-fallback"
        inference_source = "heuristic_fallback"
        confidence_label = "error_fallback"
        is_mock_inference = True
        top_class_prob = None
        stage_uncertainty = None

    # Record vision assessment
    now_ts = datetime.now(timezone.utc)
    assessment = crud.log_vision_assessment(
        db=db,
        batch_id=batch_id,
        ts=now_ts,
        image_path=str(dest_path),
        ripeness_stage=new_stage,
        confidence=confidence,
        brown_spot_ratio=brown_spot_ratio,
        ripeness_stage_raw=new_stage,
        model_version=model_version,
        inference_source=inference_source,
    )

    # Recalculate fusion prediction with latest ambient conditions (never fabricate missing signals)
    latest_ambient = crud.get_latest_ambient(db)
    temp_c = latest_ambient.temp_c if latest_ambient else None
    pressure_hpa = latest_ambient.pressure_hpa if latest_ambient else None
    gas_res = latest_ambient.gas_res_ohm if latest_ambient else None
    loss_rate = crud.calculate_weight_loss_rate(db, batch_id, hours=48.0)
    gas_baseline = crud.get_ambient_gas_baseline(db)

    pred = fusion.predict_batch_shelf_life(
        batch_id=batch_id,
        ripeness_stage=new_stage,
        temp_c=temp_c,
        pressure_hpa=pressure_hpa,
        gas_res_ohm=gas_res,
        daily_weight_loss_pct=loss_rate,
        r_baseline_ohm=gas_baseline["baseline_ohm"],
        last_telemetry_time=latest_ambient.ts if latest_ambient else None,
        last_vision_time=now_ts,
        data_source=batch.source_type,
    )

    # Save prediction
    crud.save_prediction(
        db=db,
        batch_id=batch_id,
        ts=now_ts,
        predicted_rsl_days=pred.predicted_rsl_days,
        urgency_rank=pred.urgency_rank,
        recommendation_code=pred.recommendation_code,
        recommendation_text=pred.recommendation_text,
        primary_driver=pred.primary_driver,
        factor_breakdown=pred.factor_breakdown,
    )

    # Check notification rules
    notifier.evaluate_and_notify_batches(db, [pred], force_mock=True)

    await ws_manager.broadcast("image_uploaded", {
        "batch_id": batch_id,
        "image_path": str(dest_path),
        "stage": new_stage,
        "predicted_rsl_days": pred.predicted_rsl_days,
    })

    return {
        "status": "success",
        "batch_id": batch_id,
        "ripeness_stage": new_stage,
        "predicted_rsl_days": pred.predicted_rsl_days,
        "recommendation": pred.recommendation_text,
        "model_version": model_version,
        "inference_source": inference_source,
        "confidence_label": confidence_label,
        "is_mock_inference": is_mock_inference,
        "top_class_prob": top_class_prob,
        "stage_uncertainty": stage_uncertainty,
    }


# --- Notifications & Vendor Alerts ---

@app.get("/api/notifications")
def list_notifications(limit: int = 20, db: Session = Depends(get_db)):
    """Retrieve the recent notification dispatch log."""
    logs = crud.get_recent_notifications(db, limit=limit)
    return [
        {
            "id": l.id,
            "batch_id": l.batch_id,
            "ts": l.ts,
            "urgency_level": l.urgency_level,
            "subject": l.subject,
            "body": l.body,
            "recipient": l.recipient,
            "status": l.status,
        }
        for l in logs
    ]


@app.post("/api/notifications/test")
async def trigger_test_notification(batch_id: str = "B2", db: Session = Depends(get_db)):
    """Trigger a mock vendor alert for live expo demonstration."""
    batch = crud.get_batch(db, batch_id)
    batch_name = batch.name if batch else f"Batch {batch_id}"

    log_entry = notifier.dispatch_notification(
        db=db,
        batch_id=batch_id,
        batch_name=batch_name,
        rsl_days=0.8,
        urgency_level="CRITICAL",
        recommendation_code="SELL_NOW",
        recommendation_text="Sell immediately; apply 30% markdown or divert to processing within 24 hours.",
        primary_driver="High Storage Heat (33.2°C)",
        factor_breakdown={
            "temperature": {"value_c": 33.2, "impact_summary": "130% faster decay"},
            "ripeness_stage": {"value": 6.1, "status": "Overripe"},
            "weight_loss": {"rate_pct_day": 2.8},
        },
        recipient="vendor@market.local",
        force_mock=True,
    )

    await ws_manager.broadcast("notification_dispatched", {
        "id": log_entry.id,
        "subject": log_entry.subject,
        "urgency_level": log_entry.urgency_level,
    })

    return {
        "status": "success",
        "subject": log_entry.subject,
        "urgency_level": log_entry.urgency_level,
        "recipient": log_entry.recipient,
        "body": log_entry.body,
    }


# --- Simulation Controls (Digital Twin) ---

@app.post("/api/simulation/control")
def update_simulation_controls(
    temp_offset_c: float = Query(0.0),
    time_multiplier: float = Query(60.0),
):
    """Adjust digital twin sliders (temperature perturbation and fast-forward speed)."""
    sensor_sim.set_perturbation(temp_offset=temp_offset_c)
    sensor_sim.set_time_multiplier(time_multiplier)
    return {
        "status": "success",
        "temp_offset_c": sensor_sim.temp_offset_c,
        "time_multiplier": sensor_sim.time_multiplier,
    }


@app.post("/api/simulation/step")
async def step_simulation(db: Session = Depends(get_db)):
    """Step the simulation clock forward and generate/persist new telemetry, weights, and predictions."""
    # 1. Step ambient climate
    telemetry = sensor_sim.step(real_dt_seconds=1.0)
    mqtt_worker.process_payload(
        "spoilage/ambient/telemetry",
        telemetry.model_dump(mode="json"),
        enforced_source="simulated",
    )

    # 2. Step multi-batch weights
    weights = weight_sim.step(current_time=sensor_sim.simulated_time, temp_c=telemetry.temp_c)
    for w in weights:
        mqtt_worker.process_payload(f"spoilage/{w.batch_id}/weight", w.model_dump(mode="json"))

    # 3. Step images for batches using real vision inference (memoized) + temporal smoothing
    vision_meta: Dict[str, Any] = {}
    for batch_id in ["B1", "B2", "B3"]:
        prev_vision = crud.get_latest_vision(db, batch_id)
        prev_smoothed = prev_vision.ripeness_stage if prev_vision else None

        img_path, in_training_set = image_replay.get_held_out_frame_for_time(
            batch_id, sensor_sim.simulated_time, temp_c=telemetry.temp_c
        )
        if img_path is not None and Path(img_path).exists():
            classification = classify_replayed_frame(img_path, vision_classifier)
            raw_stage = float(classification["ripeness_stage"])
            confidence = float(classification.get("confidence", 0.85))
            brown_spot_ratio = float(classification.get("brown_spot_ratio", 0.0))
            model_version = classification.get("model_version")
            inference_source = classification.get("inference_source", "model")
        else:
            raw_stage = image_replay.get_stage_for_time(
                batch_id, sensor_sim.simulated_time, temp_c=telemetry.temp_c
            )
            confidence = 1.0
            brown_spot_ratio = 0.08 if raw_stage >= 5.5 else 0.0
            model_version = "dataset-replay-schedule"
            inference_source = "dataset_label"
            in_training_set = False

        smoothed_stage = apply_temporal_smoothing(raw_stage, prev_smoothed)

        crud.log_vision_assessment(
            db=db,
            batch_id=batch_id,
            ts=sensor_sim.simulated_time,
            image_path=str(img_path) if img_path is not None else "",
            ripeness_stage=smoothed_stage,
            confidence=confidence,
            brown_spot_ratio=brown_spot_ratio,
            ripeness_stage_raw=raw_stage,
            model_version=model_version,
            inference_source=inference_source,
        )
        vision_meta[batch_id] = {
            "ripeness_stage": smoothed_stage,
            "ripeness_stage_raw": raw_stage,
            "model_version": model_version,
            "inference_source": inference_source,
            "frame_in_training_set": in_training_set,
        }

    # 4. Re-rank all batches using simulated clock
    mqtt_worker._evaluate_all_batches(
        db,
        telemetry.temp_c,
        telemetry.pressure_hpa,
        telemetry.gas_res_ohm,
        reference_time=sensor_sim.simulated_time,
        data_source="simulated",
    )

    # Fetch updated batch states
    batches_summary = list_batches(status="active", db=db)
    await ws_manager.broadcast("simulation_stepped", {
        "telemetry": telemetry.model_dump(mode="json"),
        "batches": batches_summary,
    })

    return {
        "status": "success",
        "simulated_time": sensor_sim.simulated_time,
        "telemetry": telemetry,
        "batches": batches_summary,
        "vision_meta": vision_meta,
    }


# --- Recorded Field Run Playback Endpoints ---

@app.get("/api/recorded-run")
def get_recorded_run():
    """Retrieve pre-recorded multi-day real banana run manifest and timeline."""
    from simulator.record_runner import get_recorded_run_manifest
    return get_recorded_run_manifest()


@app.post("/api/recorded-run/load")
def load_recorded_run(db: Session = Depends(get_db)):
    """Load the pre-recorded multi-day historical run into active SQLite database for inspection."""
    from simulator.record_runner import load_recorded_run_into_db
    records_count = load_recorded_run_into_db(db)
    return {
        "status": "success",
        "message": f"Loaded {records_count} historical checkpoints into database",
    }


# --- Vendor Product API Endpoints (Sell-First Advisor Frontend Contract) ---

def _stage_to_plain_word(stage: float) -> str:
    if stage < 2.2:
        return "Green"
    if stage < 3.8:
        return "Yellow"
    if stage < 5.2:
        return "Ripe"
    if stage < 6.2:
        return "Overripe"
    return "Spoiling"


def _rsl_to_status(days_left: Optional[float]) -> str:
    if days_left is None:
        return "waiting"
    if days_left <= 2.0:
        return "sell_today"
    if days_left <= 4.0:
        return "sell_soon"
    return "fine"


@app.get("/api/ranking")
def get_ranking(status: str = "active", db: Session = Depends(get_db)):
    """Vendor-facing ordered batch ranking list (null days_left sorts last)."""
    raw_batches = list_batches(status=status, db=db)
    ranked = []
    for b in raw_batches:
        weights = (
            db.query(models.WeightReading)
            .filter(models.WeightReading.batch_id == b["id"])
            .order_by(models.WeightReading.ts)
            .limit(10)
            .all()
        )
        weight_trend = [w.weight_g for w in weights] if weights else [b["initial_weight_g"], b["current_weight_g"]]
        days_left = round(float(b["predicted_rsl_days"]), 1) if b["predicted_rsl_days"] is not None else None
        stage_num = b["ripeness_stage"]
        stage_label = _stage_to_plain_word(stage_num) if stage_num is not None else "Waiting for data"
        stage_idx = min(7, max(1, round(stage_num))) if stage_num is not None else 1
        ranked.append({
            "batch_id": b["id"],
            "name": b["name"],
            "days_left": days_left,
            "status": _rsl_to_status(days_left),
            "stage": stage_label,
            "photo_url": f"/static/assets/banana_stage_{stage_idx}.svg",
            "weight_trend": weight_trend,
            "current_weight_g": b["current_weight_g"],
            "initial_weight_g": b["initial_weight_g"],
            "batch_status": b["status"],
            "assessment_completeness": b["assessment_completeness"],
            "telemetry_is_stale": b["telemetry_is_stale"],
            "vision_is_stale": b["vision_is_stale"],
            "is_stale": b["is_stale"],
        })
    ranked.sort(key=lambda x: (x["days_left"] is None, x["days_left"] if x["days_left"] is not None else float("inf")))
    return ranked


@app.get("/api/batches/{batch_id}")
def get_batch_detail(batch_id: str, db: Session = Depends(get_db)):
    """Detailed vendor view for a single batch including photo history and 7-day charts."""
    batch = crud.get_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    weights = (
        db.query(models.WeightReading)
        .filter(models.WeightReading.batch_id == batch_id)
        .order_by(models.WeightReading.ts)
        .all()
    )
    visions = (
        db.query(models.VisionAssessment)
        .filter(models.VisionAssessment.batch_id == batch_id)
        .order_by(models.VisionAssessment.ts)
        .all()
    )
    preds = (
        db.query(models.Prediction)
        .filter(models.Prediction.batch_id == batch_id)
        .order_by(models.Prediction.ts)
        .all()
    )
    ambient = crud.get_ambient_history(db, hours=168.0)

    latest_pred = preds[-1] if preds else None
    latest_vision = visions[-1] if visions else None
    latest_ambient = crud.get_latest_ambient(db)
    days_left = (
        round(latest_pred.predicted_rsl_days, 1)
        if (latest_pred and latest_pred.predicted_rsl_days is not None)
        else None
    )
    stage_num = latest_vision.ripeness_stage if latest_vision else None
    data_source, ref_time = _resolve_clock_for_batch(batch.source_type, latest_ambient)
    staleness = fusion.evaluate_staleness(
        last_telemetry_time=latest_ambient.ts if latest_ambient else None,
        last_vision_time=latest_vision.ts if latest_vision else None,
        reference_time=ref_time,
        data_source=data_source,
    )

    return {
        "batch_id": batch.id,
        "name": batch.name,
        "initial_weight_g": batch.initial_weight_g,
        "current_weight_g": weights[-1].weight_g if weights else batch.initial_weight_g,
        "status": _rsl_to_status(days_left),
        "batch_status": batch.status,
        "days_left": days_left,
        "stage": _stage_to_plain_word(stage_num) if stage_num is not None else "Waiting for data",
        "advice": latest_pred.recommendation_text if latest_pred else "Waiting for data.",
        "signals": ["Recent batch photo", "Weight change on tray", "Storage room temperature & air"],
        "is_stale": staleness["is_stale"],
        "telemetry_is_stale": staleness["telemetry_is_stale"],
        "vision_is_stale": staleness["vision_is_stale"],
        "photo_history": [
            {
                "ts": v.ts.isoformat(),
                "stage": _stage_to_plain_word(v.ripeness_stage),
                "photo_url": v.image_path,
            }
            for v in visions[-7:]
        ],
        "charts": {
            "weight_lost": [{"ts": w.ts.isoformat(), "value": w.weight_loss_pct} for w in weights[-14:]],
            "days_left": [{"ts": p.ts.isoformat(), "value": p.predicted_rsl_days} for p in preds[-14:]],
            "ambient": [{"ts": a.ts.isoformat(), "temp_c": a.temp_c, "pressure_hpa": a.pressure_hpa} for a in ambient[-14:]],
        },
    }


@app.post("/api/batches/{batch_id}/sold")
def mark_batch_sold(batch_id: str, db: Session = Depends(get_db)):
    """Mark a batch as sold."""
    batch = crud.get_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    batch.status = "sold"
    db.commit()
    return {"status": "success", "batch_id": batch_id, "sold_on": datetime.now(timezone.utc).isoformat()}


@app.delete("/api/batches/{batch_id}")
def delete_batch(batch_id: str, db: Session = Depends(get_db)):
    """Delete a batch."""
    batch = crud.get_batch(db, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    db.delete(batch)
    db.commit()
    return {"status": "success", "batch_id": batch_id}


@app.get("/api/ambient")
def get_ambient_simple(db: Session = Depends(get_db)):
    """Shared storage room conditions using dynamic ambient gas baseline."""
    latest = crud.get_latest_ambient(db)
    gas_baseline = crud.get_ambient_gas_baseline(db)
    if not latest:
        return {
            "temp_c": None,
            "pressure_hpa": None,
            "air_quality": "Normal",
            "baseline_ohm": gas_baseline["baseline_ohm"],
            "baseline_source": gas_baseline["baseline_source"],
            "gas_deviation_pct": 0.0,
            "is_stale": False,
            "ts": None,
        }
    gas_info = fusion.classify_gas_status(latest.gas_res_ohm, gas_baseline["baseline_ohm"])
    data_source, ref_time = _resolve_clock_for_batch(latest.source or "live", latest)
    staleness = fusion.evaluate_staleness(
        last_telemetry_time=latest.ts,
        reference_time=ref_time,
        data_source=data_source,
    )
    return {
        "temp_c": round(latest.temp_c, 1),
        "pressure_hpa": round(latest.pressure_hpa, 1) if latest.pressure_hpa is not None else None,
        "air_quality": gas_info["air_quality"],
        "baseline_ohm": gas_baseline["baseline_ohm"],
        "baseline_source": gas_baseline["baseline_source"],
        "gas_deviation_pct": gas_info["deviation_pct"],
        "is_stale": staleness["telemetry_is_stale"],
        "ts": latest.ts.isoformat(),
    }


@app.get("/api/gas-baseline")
def get_gas_baseline_status(db: Session = Depends(get_db)):
    """Return current shared ambient gas baseline and source metadata."""
    return crud.get_ambient_gas_baseline(db)


@app.post("/api/gas-baseline/reset")
def reset_gas_baseline(
    baseline_ohm: Optional[float] = Query(None, gt=0.0),
    db: Session = Depends(get_db),
):
    """Reset the ambient gas baseline warm-up window for a new monitoring run."""
    state = crud.reset_ambient_gas_baseline(db, baseline_ohm=baseline_ohm)
    return {"status": "success", **state}


def _parse_optional_iso_dt(value: Optional[str], param_name: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid ISO timestamp for '{param_name}': {value}")


@app.get("/api/telemetry/export/csv")
def export_telemetry_csv(
    from_raw: Optional[str] = Query(None, alias="from", description="Start ISO timestamp filter"),
    to_raw: Optional[str] = Query(None, alias="to", description="End ISO timestamp filter"),
    source: Optional[str] = Query(None, description="Optional source filter (live, simulated, recorded)"),
    db: Session = Depends(get_db),
):
    """Export ambient telemetry and aligned per-batch weights as chunked RFC 4180 CSV."""
    from_ts = _parse_optional_iso_dt(from_raw, "from")
    to_ts = _parse_optional_iso_dt(to_raw, "to")

    now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    src_slug = source if source else "all"
    filename = f"spoilage_telemetry_{src_slug}_{now_str}.csv"
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Content-Type": "text/csv; charset=utf-8",
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0",
        "X-Content-Type-Options": "nosniff",
    }

    return StreamingResponse(
        content=crud.iter_telemetry_csv_chunks(
            db=db,
            from_ts=from_ts,
            to_ts=to_ts,
            source=source,
            chunk_size=100,
        ),
        media_type="text/csv",
        headers=headers,
    )


@app.get("/api/alerts")
def get_vendor_alerts(limit: int = 30, db: Session = Depends(get_db)):
    """Plain-language alert list for vendors."""
    logs = crud.get_recent_notifications(db, limit=limit)
    return [
        {
            "id": l.id,
            "batch_id": l.batch_id,
            "type": "sell_today" if l.urgency_level == "CRITICAL" else "info",
            "message": l.subject,
            "ts": l.ts.isoformat(),
        }
        for l in logs
    ]


@app.get("/api/meta")
def get_app_meta(db: Session = Depends(get_db)):
    """Return active data mode, last updated timestamp, and MQTT rejected readings count."""
    latest = crud.get_latest_ambient(db)
    mode = "simulation"
    if latest and latest.source in ("recorded", "live", "simulated"):
        mode = "simulation" if latest.source == "simulated" else latest.source
    return {
        "mode": mode,
        "last_updated": latest.ts.isoformat() if latest else datetime.now(timezone.utc).isoformat(),
        "rejected_readings": mqtt_worker.rejected_readings,
    }


@app.post("/api/sim/control")
def sim_control_body(payload: Dict[str, Any]):
    """Accept Simulation Lab JSON controls: {play, speed, day, temp_c}."""
    if "temp_c" in payload:
        sensor_sim.set_perturbation(temp_offset=float(payload["temp_c"]) - sensor_sim.base_temp_c)
    if "speed" in payload:
        sensor_sim.set_time_multiplier(float(payload["speed"]))
    return {"status": "success", "applied": payload}


@app.post("/api/sim/batches")
def sim_add_virtual_batch(payload: Dict[str, Any], db: Session = Depends(get_db)):
    """Add a virtual batch in Simulation Lab: {reference_id, start_offset}."""
    ref_id = payload.get("reference_id", "Ref-Cavendish")
    start_offset = float(payload.get("start_offset", 0))
    new_id = f"V{len(crud.get_all_batches(db)) + 1}"
    crud.create_batch(db, new_id, f"{ref_id} (+{int(start_offset)}d)", 1000.0, "simulated")
    return {"status": "success", "batch_id": new_id}


# --- WebSocket Streaming Endpoint ---

@app.websocket("/ws/live")
async def websocket_live_feed(websocket: WebSocket):
    """Real-time live WebSocket stream for dashboard clients."""
    await ws_manager.connect(websocket)
    try:
        # Send initial state snapshot upon connection
        db = SessionLocal()
        try:
            latest_ambient = crud.get_latest_ambient(db)
            batches_summary = list_batches(status="active", db=db)
            await websocket.send_text(json.dumps({
                "event": "initial_state",
                "data": {
                    "latest_ambient": {
                        "temp_c": latest_ambient.temp_c if latest_ambient else None,
                        "pressure_hpa": latest_ambient.pressure_hpa if latest_ambient else None,
                        "gas_res_ohm": latest_ambient.gas_res_ohm if latest_ambient else None,
                        "ts": latest_ambient.ts.isoformat() if latest_ambient else None,
                    },
                    "batches": batches_summary,
                }
            }))
        finally:
            db.close()

        while True:
            # Keep connection open; receive any client commands (e.g. ping/slider changes)
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("action") == "set_sliders":
                    sensor_sim.set_perturbation(
                        temp_offset=msg.get("temp_offset_c", 0.0),
                    )
            except Exception:
                pass
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
