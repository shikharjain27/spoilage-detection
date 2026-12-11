"""Core Product API Router (`/api/v1/*`) — Authenticated Multi-Vendor Workspace.

Strictly scoped by `vendor_id` (via HTTP-only JWT cookie for browser sessions and
`X-Device-Token` for headless ESP32-CAM hardware ingestion) against `data/spoilage.db`.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend import auth, crud, fusion, models, notifier, schemas
from backend.database import get_db
from vision.classifier import BananaRipenessClassifier
from vision.cropper import MultiBatchCropper
from vision.normalizer import LightingNormalizer

router = APIRouter(prefix="/api/v1", tags=["Core Product v1 (Multi-Vendor)"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

_vision_classifier = BananaRipenessClassifier()
_batch_cropper = MultiBatchCropper()
_lighting_normalizer = LightingNormalizer()


# --- Schemas ---

class RegisterIn(BaseModel):
    email: str = Field(..., min_length=3, max_length=256)
    password: str = Field(..., min_length=6, max_length=128)
    business_name: str = Field(..., min_length=1, max_length=128)


class LoginIn(BaseModel):
    email: str
    password: str


class CreateBatchIn(BaseModel):
    id: Optional[str] = Field(None, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    initial_weight_g: float = Field(..., gt=0.0)


class NotificationRuleIn(BaseModel):
    recipient_email: str = Field(..., min_length=3, max_length=256)
    immediate_alerts_enabled: bool = True
    rsl_alert_threshold_days: float = Field(1.0, ge=0.2, le=7.0)
    cooldown_hours: float = Field(6.0, ge=0.5, le=72.0)
    daily_digest_enabled: bool = True
    daily_digest_hour_utc: int = Field(2, ge=0, le=23)


# --- Helpers ---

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


def _evaluate_vendor_batches(db: Session, vendor: models.Vendor) -> List[fusion.FusionResult]:
    """Re-evaluate all active batches belonging strictly to `vendor.id`."""
    batches = crud.get_all_batches(db, status="active", vendor_id=vendor.id)
    if not batches:
        return []

    latest_ambient = crud.get_latest_ambient(db, vendor_id=vendor.id)
    gas_baseline = crud.get_ambient_gas_baseline(db, vendor_id=vendor.id)
    temp_c = latest_ambient.temp_c if latest_ambient else None
    pressure_hpa = latest_ambient.pressure_hpa if latest_ambient else None
    gas_res = latest_ambient.gas_res_ohm if latest_ambient else None

    results: List[fusion.FusionResult] = []
    for b in batches:
        latest_vision = crud.get_latest_vision(db, b.id)
        loss_rate = crud.calculate_weight_loss_rate(db, b.id, hours=48.0)
        res = fusion.predict_batch_shelf_life(
            batch_id=b.id,
            ripeness_stage=latest_vision.ripeness_stage if latest_vision else None,
            temp_c=temp_c,
            pressure_hpa=pressure_hpa,
            gas_res_ohm=gas_res,
            daily_weight_loss_pct=loss_rate,
            r_baseline_ohm=gas_baseline["baseline_ohm"],
            last_telemetry_time=latest_ambient.ts if latest_ambient else None,
            last_vision_time=latest_vision.ts if latest_vision else None,
            data_source="live",
        )
        results.append(res)

    ranked = fusion.rank_batches(results)
    now_ts = datetime.now(timezone.utc)
    for r in ranked:
        crud.save_prediction(
            db=db,
            batch_id=r.batch_id,
            ts=now_ts,
            predicted_rsl_days=r.predicted_rsl_days,
            urgency_rank=r.urgency_rank,
            recommendation_code=r.recommendation_code,
            recommendation_text=r.recommendation_text,
            primary_driver=r.primary_driver,
            factor_breakdown=r.factor_breakdown,
        )

    notifier.evaluate_vendor_immediate_alerts(db, vendor, ranked, force_mock=False)
    return ranked


def _resolve_or_create_vendor_batch(
    db: Session,
    vendor: models.Vendor,
    raw_batch_id: str,
    default_weight_g: float = 1000.0,
) -> models.Batch:
    """Resolve a vendor's batch by exact ID or scoped alias, creating safely if new."""
    direct = crud.get_batch(db, raw_batch_id, vendor_id=vendor.id)
    if direct:
        return direct

    scoped_id = f"{vendor.id[:8]}_{raw_batch_id}"
    scoped = crud.get_batch(db, scoped_id, vendor_id=vendor.id)
    if scoped:
        return scoped

    # Check if raw_batch_id is unused globally; otherwise use vendor-scoped ID
    existing_global = crud.get_batch(db, raw_batch_id)
    chosen_id = scoped_id if existing_global is not None else raw_batch_id
    return crud.create_batch(
        db=db,
        batch_id=chosen_id,
        name=f"Batch {raw_batch_id}",
        initial_weight_g=default_weight_g,
        source_type="live",
        vendor_id=vendor.id,
    )


def _batch_image_url(batch_id: str, vision: Optional[models.VisionAssessment]) -> str:
    if vision and vision.image_path:
        p = Path(vision.image_path)
        if p.exists():
            return f"/api/v1/batches/{batch_id}/images/{p.name}"
    stage_idx = min(7, max(1, round(vision.ripeness_stage))) if vision else 1
    return f"/static/assets/banana_stage_{stage_idx}.svg"


# --- Auth Endpoints ---

@router.post("/auth/register")
def register_vendor(
    payload: RegisterIn,
    response: Response,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Create a new vendor account with Hybrid default notification rules and device token."""
    normalized_email = payload.email.strip().lower()
    if db.query(models.Vendor).filter(models.Vendor.email == normalized_email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    vendor_id = uuid.uuid4().hex[:24]
    raw_device_token = auth.generate_device_token()
    vendor = models.Vendor(
        id=vendor_id,
        email=normalized_email,
        password_hash=auth.hash_password(payload.password),
        business_name=payload.business_name.strip(),
        device_token_hash=auth.hash_device_token(raw_device_token),
    )
    db.add(vendor)
    db.flush()

    # Pre-populate Option C rules with Option A Hybrid defaults
    rule = models.VendorNotificationRule(
        vendor_id=vendor_id,
        recipient_email=normalized_email,
        immediate_alerts_enabled=True,
        rsl_alert_threshold_days=1.0,
        cooldown_hours=6.0,
        daily_digest_enabled=True,
        daily_digest_hour_utc=2,
    )
    db.add(rule)
    db.commit()

    jwt_token = auth.create_access_token(vendor.id, vendor.email)
    auth.set_session_cookie(response, jwt_token)

    return {
        "vendor": {
            "id": vendor.id,
            "email": vendor.email,
            "business_name": vendor.business_name,
        },
        "device_token": raw_device_token,
    }


@router.post("/auth/login")
def login_vendor(
    payload: LoginIn,
    response: Response,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Authenticate an existing vendor and set HTTP-only JWT cookie."""
    normalized_email = payload.email.strip().lower()
    vendor = db.query(models.Vendor).filter(models.Vendor.email == normalized_email).first()
    if not vendor or not auth.verify_password(payload.password, vendor.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    jwt_token = auth.create_access_token(vendor.id, vendor.email)
    auth.set_session_cookie(response, jwt_token)

    return {
        "vendor": {
            "id": vendor.id,
            "email": vendor.email,
            "business_name": vendor.business_name,
        }
    }


@router.post("/auth/logout")
def logout_vendor(response: Response) -> Dict[str, str]:
    auth.clear_session_cookie(response)
    return {"status": "logged_out"}


@router.get("/auth/me")
def get_me(vendor: models.Vendor = Depends(auth.get_current_vendor)) -> Dict[str, Any]:
    return {
        "id": vendor.id,
        "email": vendor.email,
        "business_name": vendor.business_name,
        "created_at": vendor.created_at.isoformat(),
    }


# --- Vendor Workspace Endpoints (Strict Tenant Scoping) ---

@router.get("/meta")
def get_core_meta(
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    latest = crud.get_latest_ambient(db, vendor_id=vendor.id)
    return {
        "mode": "live",
        "vendor_id": vendor.id,
        "business_name": vendor.business_name,
        "last_updated": latest.ts.isoformat() if latest else None,
    }


@router.get("/ranking")
def get_core_ranking(
    status: str = "active",
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    batches = crud.get_all_batches(db, status=status, vendor_id=vendor.id)
    latest_ambient = crud.get_latest_ambient(db, vendor_id=vendor.id)
    ranked: List[Dict[str, Any]] = []

    for b in batches:
        weights = (
            db.query(models.WeightReading)
            .filter(models.WeightReading.batch_id == b.id)
            .order_by(models.WeightReading.ts)
            .limit(10)
            .all()
        )
        latest_w = weights[-1] if weights else None
        latest_v = crud.get_latest_vision(db, b.id)
        latest_p = (
            db.query(models.Prediction)
            .filter(models.Prediction.batch_id == b.id)
            .order_by(models.Prediction.ts.desc())
            .first()
        )
        days_left = (
            round(float(latest_p.predicted_rsl_days), 1)
            if (latest_p and latest_p.predicted_rsl_days is not None)
            else None
        )
        stage_num = latest_v.ripeness_stage if latest_v else None
        staleness = fusion.evaluate_staleness(
            last_telemetry_time=latest_ambient.ts if latest_ambient else None,
            last_vision_time=latest_v.ts if latest_v else None,
            data_source="live",
        )
        ranked.append({
            "batch_id": b.id,
            "name": b.name,
            "days_left": days_left,
            "status": _rsl_to_status(days_left),
            "stage": _stage_to_plain_word(stage_num) if stage_num is not None else "Waiting for data",
            "photo_url": _batch_image_url(b.id, latest_v),
            "weight_trend": [w.weight_g for w in weights] if weights else [b.initial_weight_g],
            "current_weight_g": latest_w.weight_g if latest_w else b.initial_weight_g,
            "initial_weight_g": b.initial_weight_g,
            "batch_status": b.status,
            "is_stale": staleness["is_stale"],
            "telemetry_is_stale": staleness["telemetry_is_stale"],
            "vision_is_stale": staleness["vision_is_stale"],
        })

    ranked.sort(
        key=lambda x: (x["days_left"] is None, x["days_left"] if x["days_left"] is not None else float("inf"))
    )
    return ranked


@router.post("/batches")
def create_core_batch(
    payload: CreateBatchIn,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if payload.id:
        existing_other = (
            db.query(models.Batch)
            .filter(models.Batch.id == payload.id, models.Batch.vendor_id != vendor.id)
            .first()
        )
        if existing_other:
            batch_id = f"{vendor.id[:8]}_{payload.id}"
        else:
            batch_id = payload.id
    else:
        batch_id = f"B-{uuid.uuid4().hex[:6].upper()}"

    batch = crud.create_batch(
        db=db,
        batch_id=batch_id,
        name=payload.name.strip(),
        initial_weight_g=payload.initial_weight_g,
        source_type="live",
        vendor_id=vendor.id,
    )
    return {"status": "success", "batch": {"id": batch.id, "name": batch.name}}


@router.get("/batches/{batch_id}")
def get_core_batch_detail(
    batch_id: str,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    batch = crud.get_batch(db, batch_id, vendor_id=vendor.id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    weights = (
        db.query(models.WeightReading)
        .filter(models.WeightReading.batch_id == batch.id)
        .order_by(models.WeightReading.ts)
        .all()
    )
    visions = (
        db.query(models.VisionAssessment)
        .filter(models.VisionAssessment.batch_id == batch.id)
        .order_by(models.VisionAssessment.ts)
        .all()
    )
    preds = (
        db.query(models.Prediction)
        .filter(models.Prediction.batch_id == batch.id)
        .order_by(models.Prediction.ts)
        .all()
    )
    ambient = crud.get_ambient_history(db, hours=168.0, vendor_id=vendor.id)

    latest_pred = preds[-1] if preds else None
    latest_vision = visions[-1] if visions else None
    latest_ambient = crud.get_latest_ambient(db, vendor_id=vendor.id)
    days_left = (
        round(latest_pred.predicted_rsl_days, 1)
        if (latest_pred and latest_pred.predicted_rsl_days is not None)
        else None
    )
    stage_num = latest_vision.ripeness_stage if latest_vision else None
    staleness = fusion.evaluate_staleness(
        last_telemetry_time=latest_ambient.ts if latest_ambient else None,
        last_vision_time=latest_vision.ts if latest_vision else None,
        data_source="live",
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
        "advice": latest_pred.recommendation_text if latest_pred else "Waiting for sensor or camera data.",
        "photo_url": _batch_image_url(batch.id, latest_vision),
        "is_stale": staleness["is_stale"],
        "photo_history": [
            {
                "ts": v.ts.isoformat(),
                "stage": _stage_to_plain_word(v.ripeness_stage),
                "photo_url": _batch_image_url(batch.id, v),
            }
            for v in visions[-7:]
        ],
        "charts": {
            "weight_lost": [{"ts": w.ts.isoformat(), "value": w.weight_loss_pct} for w in weights[-14:]],
            "days_left": [{"ts": p.ts.isoformat(), "value": p.predicted_rsl_days} for p in preds[-14:]],
            "ambient": [{"ts": a.ts.isoformat(), "temp_c": a.temp_c, "pressure_hpa": a.pressure_hpa} for a in ambient[-14:]],
        },
    }


@router.get("/batches/{batch_id}/images/{filename}")
def serve_core_batch_image(
    batch_id: str,
    filename: str,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
):
    batch = crud.get_batch(db, batch_id, vendor_id=vendor.id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    path = (UPLOAD_DIR / filename).resolve()
    if UPLOAD_DIR.resolve() not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path)


@router.post("/batches/{batch_id}/sold")
def mark_core_batch_sold(
    batch_id: str,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    batch = crud.get_batch(db, batch_id, vendor_id=vendor.id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    batch.status = "sold"
    db.commit()
    return {"status": "success", "batch_id": batch_id}


@router.delete("/batches/{batch_id}")
def delete_core_batch(
    batch_id: str,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    batch = crud.get_batch(db, batch_id, vendor_id=vendor.id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    db.delete(batch)
    db.commit()
    return {"status": "success", "batch_id": batch_id}


@router.get("/ambient")
def get_core_ambient(
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    latest = crud.get_latest_ambient(db, vendor_id=vendor.id)
    gas_baseline = crud.get_ambient_gas_baseline(db, vendor_id=vendor.id)
    if not latest:
        return {
            "temp_c": None,
            "pressure_hpa": None,
            "air_quality": "Normal",
            "baseline_ohm": gas_baseline["baseline_ohm"],
            "is_stale": False,
            "ts": None,
        }
    gas_info = fusion.classify_gas_status(latest.gas_res_ohm, gas_baseline["baseline_ohm"])
    staleness = fusion.evaluate_staleness(last_telemetry_time=latest.ts, data_source="live")
    return {
        "temp_c": round(latest.temp_c, 1),
        "pressure_hpa": round(latest.pressure_hpa, 1) if latest.pressure_hpa is not None else None,
        "air_quality": gas_info["air_quality"],
        "baseline_ohm": gas_baseline["baseline_ohm"],
        "gas_deviation_pct": gas_info["deviation_pct"],
        "is_stale": staleness["telemetry_is_stale"],
        "ts": latest.ts.isoformat(),
    }


@router.get("/alerts")
def get_core_alerts(
    limit: int = 30,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    logs = crud.get_recent_notifications(db, limit=limit, vendor_id=vendor.id)
    return [
        {
            "id": l.id,
            "batch_id": l.batch_id,
            "type": "sell_today" if l.urgency_level == "CRITICAL" else "info",
            "message": l.subject,
            "status": l.status,
            "recipient": l.recipient,
            "ts": l.ts.isoformat(),
        }
        for l in logs
    ]


@router.get("/telemetry/export/csv")
def export_core_csv(
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
):
    filename = f"sellfirst_{vendor.id[:8]}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Content-Type": "text/csv; charset=utf-8",
        "X-Content-Type-Options": "nosniff",
    }
    return StreamingResponse(
        content=crud.iter_telemetry_csv_chunks(db=db, vendor_id=vendor.id),
        media_type="text/csv",
        headers=headers,
    )


# --- Vendor Settings & Device Token ---

@router.get("/settings/notifications")
def get_notification_settings(
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    rule = vendor.notification_rule
    if not rule:
        rule = models.VendorNotificationRule(
            vendor_id=vendor.id,
            recipient_email=vendor.email,
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)

    return {
        "recipient_email": rule.recipient_email,
        "immediate_alerts_enabled": rule.immediate_alerts_enabled,
        "rsl_alert_threshold_days": rule.rsl_alert_threshold_days,
        "cooldown_hours": rule.cooldown_hours,
        "daily_digest_enabled": rule.daily_digest_enabled,
        "daily_digest_hour_utc": rule.daily_digest_hour_utc,
        "last_digest_sent_at": rule.last_digest_sent_at.isoformat() if rule.last_digest_sent_at else None,
    }


@router.put("/settings/notifications")
def update_notification_settings(
    payload: NotificationRuleIn,
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    rule = vendor.notification_rule
    if not rule:
        rule = models.VendorNotificationRule(vendor_id=vendor.id, recipient_email=payload.recipient_email)
        db.add(rule)

    rule.recipient_email = payload.recipient_email.strip()
    rule.immediate_alerts_enabled = payload.immediate_alerts_enabled
    rule.rsl_alert_threshold_days = payload.rsl_alert_threshold_days
    rule.cooldown_hours = payload.cooldown_hours
    rule.daily_digest_enabled = payload.daily_digest_enabled
    rule.daily_digest_hour_utc = payload.daily_digest_hour_utc
    rule.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rule)
    return get_notification_settings(vendor=vendor, db=db)


@router.post("/settings/device-token/rotate")
def rotate_device_token(
    vendor: models.Vendor = Depends(auth.get_current_vendor),
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    """Generate a fresh `X-Device-Token` for the vendor's ESP32-CAM hardware node."""
    raw_token = auth.generate_device_token()
    vendor.device_token_hash = auth.hash_device_token(raw_token)
    db.commit()
    return {"device_token": raw_token}


# --- Headless Hardware Ingestion (`X-Device-Token` -> `vendor_id`) ---

@router.post("/ingest/telemetry")
def ingest_vendor_telemetry(
    telemetry: schemas.AmbientTelemetry,
    vendor: models.Vendor = Depends(auth.get_vendor_by_device_token),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    enforced = schemas.AmbientTelemetry(
        ts=telemetry.ts,
        temp_c=telemetry.temp_c,
        pressure_hpa=telemetry.pressure_hpa,
        gas_res_ohm=telemetry.gas_res_ohm,
        co2_ppm=None,
        source="live",
    )
    crud.log_ambient_telemetry(db, enforced, vendor_id=vendor.id)
    ranked = _evaluate_vendor_batches(db, vendor)
    return {
        "status": "success",
        "vendor_id": vendor.id,
        "batches_evaluated": len(ranked),
    }


@router.post("/ingest/weight")
def ingest_vendor_weight(
    weight: schemas.BatchWeight,
    vendor: models.Vendor = Depends(auth.get_vendor_by_device_token),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    batch = _resolve_or_create_vendor_batch(db, vendor, weight.batch_id)
    scoped_weight = schemas.BatchWeight(
        batch_id=batch.id,
        ts=weight.ts,
        weight_g=weight.weight_g,
    )
    crud.log_weight_reading(db, scoped_weight)
    ranked = _evaluate_vendor_batches(db, vendor)
    return {"status": "success", "batch_id": batch.id, "batches_evaluated": len(ranked)}


@router.post("/ingest/upload/{batch_id}")
async def ingest_vendor_image(
    batch_id: str,
    image: UploadFile = File(...),
    vendor: models.Vendor = Depends(auth.get_vendor_by_device_token),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    batch = _resolve_or_create_vendor_batch(db, vendor, batch_id)
    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    ext = Path(image.filename).suffix.lower() if image.filename else ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    dest_path = UPLOAD_DIR / f"v_{vendor.id[:8]}_{batch.id}_{ts_str}{ext}"
    with dest_path.open("wb") as buf:
        shutil.copyfileobj(image.file, buf)

    with Image.open(dest_path) as pil_img:
        classification = _vision_classifier.classify_image(pil_img.convert("RGB"))

    now_ts = datetime.now(timezone.utc)
    crud.log_vision_assessment(
        db=db,
        batch_id=batch.id,
        ts=now_ts,
        image_path=str(dest_path),
        ripeness_stage=classification["ripeness_stage"],
        confidence=classification["confidence"],
        brown_spot_ratio=classification["brown_spot_ratio"],
        ripeness_stage_raw=classification["ripeness_stage"],
        model_version=classification.get("model_version"),
        inference_source=classification.get("inference_source"),
    )
    ranked = _evaluate_vendor_batches(db, vendor)
    pred = next((r for r in ranked if r.batch_id == batch.id), None)
    return {
        "status": "success",
        "batch_id": batch.id,
        "ripeness_stage": classification["ripeness_stage"],
        "predicted_rsl_days": pred.predicted_rsl_days if pred else None,
    }


@router.post("/ingest/composite")
async def ingest_vendor_composite(
    image: UploadFile = File(...),
    vendor: models.Vendor = Depends(auth.get_vendor_by_device_token),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    comp_dest = UPLOAD_DIR / f"v_{vendor.id[:8]}_comp_{ts_str}.jpg"
    with comp_dest.open("wb") as buf:
        shutil.copyfileobj(image.file, buf)

    with Image.open(comp_dest) as pil_img:
        crops = _batch_cropper.crop_frame(pil_img)
        gains = (1.0, 1.0, 1.0)
        if "REF" in crops:
            gains = _lighting_normalizer.compute_gains(crops["REF"])

        processed: Dict[str, float] = {}
        now_ts = datetime.now(timezone.utc)
        for slot_id in ("B1", "B2", "B3"):
            if slot_id not in crops:
                continue
            batch = _resolve_or_create_vendor_batch(db, vendor, slot_id)
            norm_crop = _lighting_normalizer.normalize(crops[slot_id], gains)
            crop_dest = UPLOAD_DIR / f"v_{vendor.id[:8]}_{slot_id}_{ts_str}.jpg"
            norm_crop.save(crop_dest, "JPEG")
            classification = _vision_classifier.classify_image(norm_crop)
            crud.log_vision_assessment(
                db=db,
                batch_id=batch.id,
                ts=now_ts,
                image_path=str(crop_dest),
                ripeness_stage=classification["ripeness_stage"],
                confidence=classification["confidence"],
                brown_spot_ratio=classification["brown_spot_ratio"],
                ripeness_stage_raw=classification["ripeness_stage"],
                model_version=classification.get("model_version"),
                inference_source=classification.get("inference_source"),
            )
            processed[batch.id] = classification["ripeness_stage"]

    _evaluate_vendor_batches(db, vendor)
    return {"status": "success", "crops_processed": processed}
