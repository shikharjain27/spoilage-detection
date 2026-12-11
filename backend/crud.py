"""Database CRUD utilities and query operations."""

from bisect import bisect_right
import csv
from datetime import datetime, timezone, timedelta
import io
from typing import Dict, Iterator, List, Optional
import json
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend import models, schemas, fusion
from backend.config import settings


def create_batch(
    db: Session,
    batch_id: str,
    name: str,
    initial_weight_g: float,
    source_type: str = "simulated",
    protect_recorded: bool = False,
    vendor_id: Optional[str] = None,
) -> models.Batch:
    """Create or update a produce batch.

    When `protect_recorded=True`, an existing batch with `source_type == "recorded"`
    cannot be relabelled or overwritten by non-recorded sources.
    """
    existing = db.query(models.Batch).filter(models.Batch.id == batch_id).first()
    if existing:
        if vendor_id is not None and existing.vendor_id not in (None, vendor_id):
            raise ValueError(f"Batch '{batch_id}' belongs to another vendor.")
        if protect_recorded and existing.source_type == "recorded" and source_type != "recorded":
            raise ValueError(
                f"Batch '{batch_id}' is tagged 'recorded' and cannot be relabelled or overwritten as '{source_type}'."
            )
        existing.name = name
        existing.initial_weight_g = initial_weight_g
        existing.source_type = source_type
        if vendor_id is not None:
            existing.vendor_id = vendor_id
        existing.status = "active"
        db.commit()
        db.refresh(existing)
        return existing

    batch = models.Batch(
        id=batch_id,
        vendor_id=vendor_id,
        name=name,
        initial_weight_g=initial_weight_g,
        source_type=source_type,
        status="active",
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return batch


def get_batch(db: Session, batch_id: str, vendor_id: Optional[str] = None) -> Optional[models.Batch]:
    """Retrieve batch by ID, optionally scoped to `vendor_id`."""
    query = db.query(models.Batch).filter(models.Batch.id == batch_id)
    if vendor_id is not None:
        query = query.filter(models.Batch.vendor_id == vendor_id)
    return query.first()


def get_all_batches(
    db: Session,
    status: Optional[str] = None,
    vendor_id: Optional[str] = None,
) -> List[models.Batch]:
    """Retrieve all batches, optionally filtered by status and vendor_id."""
    query = db.query(models.Batch)
    if vendor_id is not None:
        query = query.filter(models.Batch.vendor_id == vendor_id)
    if status:
        query = query.filter(models.Batch.status == status)
    return query.order_by(models.Batch.id).all()


def log_ambient_telemetry(
    db: Session,
    telemetry: schemas.AmbientTelemetry,
    vendor_id: Optional[str] = None,
) -> models.AmbientTelemetry:
    """Insert an ambient telemetry reading."""
    record = models.AmbientTelemetry(
        vendor_id=vendor_id,
        ts=telemetry.ts,
        temp_c=telemetry.temp_c,
        pressure_hpa=telemetry.pressure_hpa,
        gas_res_ohm=telemetry.gas_res_ohm,
        co2_ppm=telemetry.co2_ppm,
        source=telemetry.source or "live",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_latest_ambient(
    db: Session,
    vendor_id: Optional[str] = None,
) -> Optional[models.AmbientTelemetry]:
    """Get the most recent ambient telemetry reading."""
    query = db.query(models.AmbientTelemetry)
    if vendor_id is not None:
        query = query.filter(models.AmbientTelemetry.vendor_id == vendor_id)
    return query.order_by(desc(models.AmbientTelemetry.ts)).first()


def get_ambient_history(
    db: Session,
    hours: float = 24.0,
    vendor_id: Optional[str] = None,
) -> List[models.AmbientTelemetry]:
    """Get ambient telemetry records within the past N hours."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = db.query(models.AmbientTelemetry).filter(models.AmbientTelemetry.ts >= since)
    if vendor_id is not None:
        query = query.filter(models.AmbientTelemetry.vendor_id == vendor_id)
    return query.order_by(models.AmbientTelemetry.ts).all()


def log_weight_reading(db: Session, weight_data: schemas.BatchWeight) -> models.WeightReading:
    """Insert a weight reading and compute cumulative weight loss percentage."""
    batch = get_batch(db, weight_data.batch_id)
    loss_pct = 0.0
    if batch and batch.initial_weight_g > 0:
        loss_pct = max(0.0, ((batch.initial_weight_g - weight_data.weight_g) / batch.initial_weight_g) * 100.0)

    record = models.WeightReading(
        batch_id=weight_data.batch_id,
        ts=weight_data.ts,
        weight_g=weight_data.weight_g,
        weight_loss_pct=round(loss_pct, 2),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_latest_weight(db: Session, batch_id: str) -> Optional[models.WeightReading]:
    """Get the latest weight reading for a given batch."""
    return (
        db.query(models.WeightReading)
        .filter(models.WeightReading.batch_id == batch_id)
        .order_by(desc(models.WeightReading.ts))
        .first()
    )


def calculate_weight_loss_rate(db: Session, batch_id: str, hours: float = 24.0) -> Optional[float]:
    """Calculate the weight loss rate (% per day) over available weight readings.

    Returns None when fewer than 2 weight readings exist (never fabricates 0.0).
    """
    readings = (
        db.query(models.WeightReading)
        .filter(models.WeightReading.batch_id == batch_id)
        .order_by(models.WeightReading.ts)
        .all()
    )
    if len(readings) < 2:
        return None

    first = readings[0]
    last = readings[-1]
    time_delta_hours = (last.ts - first.ts).total_seconds() / 3600.0
    if time_delta_hours <= 0:
        return None

    pct_loss_diff = last.weight_loss_pct - first.weight_loss_pct
    daily_rate = (pct_loss_diff / time_delta_hours) * 24.0
    return max(0.0, round(daily_rate, 2))


def get_ambient_gas_baseline(db: Session, vendor_id: Optional[str] = None) -> dict:
    """Compute/retrieve robust shared ambient gas baseline after heater burn-in."""
    state_query = db.query(models.GasBaselineState)
    if vendor_id is not None:
        state_query = state_query.filter(models.GasBaselineState.vendor_id == vendor_id)
    state = state_query.order_by(desc(models.GasBaselineState.id)).first()

    query = db.query(models.AmbientTelemetry)
    if vendor_id is not None:
        query = query.filter(models.AmbientTelemetry.vendor_id == vendor_id)
    if state is not None and state.reset_at is not None:
        query = query.filter(models.AmbientTelemetry.ts >= state.reset_at)
    readings = query.order_by(models.AmbientTelemetry.ts).all()

    manual_val = (
        state.baseline_ohm
        if state is not None and state.baseline_source == "manual_override"
        else None
    )
    baseline_ohm, baseline_source = fusion.compute_dynamic_gas_baseline(
        [r.gas_res_ohm for r in readings],
        fallback_ohm=settings.GAS_FALLBACK_BASELINE_OHM,
        manual_baseline_ohm=manual_val,
    )

    if state is None:
        state = models.GasBaselineState(
            vendor_id=vendor_id,
            baseline_ohm=baseline_ohm,
            baseline_source=baseline_source,
        )
        db.add(state)
    elif state.baseline_source != "manual_override":
        state.baseline_ohm = baseline_ohm
        state.baseline_source = baseline_source
        state.updated_at = models.utc_now()
    db.commit()

    return {
        "baseline_ohm": baseline_ohm,
        "baseline_source": baseline_source,
        "reset_at": state.reset_at.isoformat() if state.reset_at else None,
        "sample_count": len(readings),
    }


def reset_ambient_gas_baseline(
    db: Session,
    baseline_ohm: Optional[float] = None,
    vendor_id: Optional[str] = None,
) -> dict:
    """Reset the shared ambient gas baseline tracking window for a new run."""
    now = models.utc_now()
    source = "manual_override" if (baseline_ohm is not None and baseline_ohm > 0) else "burnin_fallback_uncalibrated"
    val = round(float(baseline_ohm), 1) if (baseline_ohm is not None and baseline_ohm > 0) else settings.GAS_FALLBACK_BASELINE_OHM

    state = models.GasBaselineState(
        vendor_id=vendor_id,
        baseline_ohm=val,
        baseline_source=source,
        reset_at=now,
        updated_at=now,
    )
    db.add(state)
    db.commit()
    db.refresh(state)
    return {
        "baseline_ohm": state.baseline_ohm,
        "baseline_source": state.baseline_source,
        "reset_at": state.reset_at.isoformat(),
        "sample_count": 0,
    }


def log_vision_assessment(
    db: Session,
    batch_id: str,
    ts: datetime,
    image_path: str,
    ripeness_stage: float,
    confidence: float = 1.0,
    brown_spot_ratio: float = 0.0,
    ripeness_stage_raw: Optional[float] = None,
    model_version: Optional[str] = None,
    inference_source: Optional[str] = None,
) -> models.VisionAssessment:
    """Record a camera ripeness assessment."""
    record = models.VisionAssessment(
        batch_id=batch_id,
        ts=ts,
        image_path=image_path,
        ripeness_stage=ripeness_stage,
        ripeness_stage_raw=ripeness_stage_raw if ripeness_stage_raw is not None else ripeness_stage,
        confidence=confidence,
        brown_spot_ratio=brown_spot_ratio,
        model_version=model_version,
        inference_source=inference_source,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_latest_vision(db: Session, batch_id: str) -> Optional[models.VisionAssessment]:
    """Retrieve the most recent vision classification for a batch."""
    return (
        db.query(models.VisionAssessment)
        .filter(models.VisionAssessment.batch_id == batch_id)
        .order_by(desc(models.VisionAssessment.ts))
        .first()
    )


def save_prediction(
    db: Session,
    batch_id: str,
    ts: datetime,
    predicted_rsl_days: Optional[float],
    urgency_rank: int,
    recommendation_code: str,
    recommendation_text: str,
    primary_driver: Optional[str] = None,
    factor_breakdown: Optional[dict] = None,
) -> models.Prediction:
    """Save an RSL prediction and Sell-First ranking."""
    record = models.Prediction(
        batch_id=batch_id,
        ts=ts,
        predicted_rsl_days=predicted_rsl_days,
        urgency_rank=urgency_rank,
        recommendation_code=recommendation_code,
        recommendation_text=recommendation_text,
        primary_driver=primary_driver,
        factor_breakdown_json=json.dumps(factor_breakdown) if factor_breakdown else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_latest_predictions(db: Session) -> List[models.Prediction]:
    """Get the latest prediction for each active batch, ordered by urgency rank (1 = most urgent)."""
    subquery = (
        db.query(models.Prediction.batch_id, func.max(models.Prediction.ts).label("max_ts"))
        .group_by(models.Prediction.batch_id)
        .subquery()
    )
    return (
        db.query(models.Prediction)
        .join(subquery, (models.Prediction.batch_id == subquery.c.batch_id) & (models.Prediction.ts == subquery.c.max_ts))
        .order_by(models.Prediction.urgency_rank)
        .all()
    )


def log_notification(
    db: Session,
    batch_id: Optional[str],
    ts: datetime,
    urgency_level: str,
    subject: str,
    body: str,
    recipient: str = "vendor@local",
    status: str = "MOCK_DISPLAYED",
    vendor_id: Optional[str] = None,
) -> models.NotificationLog:
    """Save an automated notification dispatch record."""
    record = models.NotificationLog(
        vendor_id=vendor_id,
        batch_id=batch_id,
        ts=ts,
        urgency_level=urgency_level,
        subject=subject,
        body=body,
        recipient=recipient,
        status=status,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_recent_notifications(
    db: Session,
    limit: int = 20,
    vendor_id: Optional[str] = None,
) -> List[models.NotificationLog]:
    """Retrieve recent notification records."""
    query = db.query(models.NotificationLog)
    if vendor_id is not None:
        query = query.filter(models.NotificationLog.vendor_id == vendor_id)
    return query.order_by(desc(models.NotificationLog.ts)).limit(limit).all()


def iter_telemetry_csv_chunks(
    db: Session,
    from_ts: Optional[datetime] = None,
    to_ts: Optional[datetime] = None,
    source: Optional[str] = None,
    chunk_size: int = 100,
    vendor_id: Optional[str] = None,
) -> Iterator[str]:
    """Stream ambient telemetry and aligned per-batch weights as RFC 4180 CSV chunks."""
    query = db.query(models.AmbientTelemetry)
    if vendor_id is not None:
        query = query.filter(models.AmbientTelemetry.vendor_id == vendor_id)
    if from_ts is not None:
        query = query.filter(models.AmbientTelemetry.ts >= from_ts)
    if to_ts is not None:
        query = query.filter(models.AmbientTelemetry.ts <= to_ts)
    if source:
        query = query.filter(models.AmbientTelemetry.source == source)

    telemetry_rows = query.order_by(models.AmbientTelemetry.ts).all()
    batches = get_all_batches(db, vendor_id=vendor_id)
    batch_ids = [b.id for b in batches]

    # Pre-fetch per-batch weight timelines for O(log W) nearest-prior alignment
    weight_series: Dict[str, tuple[List[datetime], List[float]]] = {}
    for b_id in batch_ids:
        w_rows = (
            db.query(models.WeightReading)
            .filter(models.WeightReading.batch_id == b_id)
            .order_by(models.WeightReading.ts)
            .all()
        )
        ts_list = [
            (w.ts if w.ts.tzinfo is not None else w.ts.replace(tzinfo=timezone.utc))
            for w in w_rows
        ]
        val_list = [w.weight_g for w in w_rows]
        weight_series[b_id] = (ts_list, val_list)

    gas_baseline = get_ambient_gas_baseline(db, vendor_id=vendor_id)
    baseline_ohm = gas_baseline["baseline_ohm"]

    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")

    header = [
        "timestamp",
        "source",
        "mode",
        "temp_c",
        "pressure_hpa",
        "gas_res_ohm",
        "gas_deviation_pct",
    ] + [f"weight_{b_id}_g" for b_id in batch_ids]
    writer.writerow(header)
    yield output.getvalue()
    output.seek(0)
    output.truncate(0)

    for idx, row in enumerate(telemetry_rows, start=1):
        row_ts = row.ts if row.ts.tzinfo is not None else row.ts.replace(tzinfo=timezone.utc)
        src = row.source or "live"
        mode = "simulation" if src == "simulated" else src

        if baseline_ohm and baseline_ohm > 0 and row.gas_res_ohm < baseline_ohm:
            dev_pct = round(((baseline_ohm - row.gas_res_ohm) / baseline_ohm) * 100.0, 1)
        else:
            dev_pct = 0.0

        weight_cols = []
        for b_id in batch_ids:
            ts_list, val_list = weight_series[b_id]
            pos = bisect_right(ts_list, row_ts) - 1
            weight_cols.append(f"{val_list[pos]:.1f}" if pos >= 0 else "")

        writer.writerow(
            [
                row_ts.isoformat(),
                src,
                mode,
                f"{row.temp_c:.2f}",
                f"{row.pressure_hpa:.1f}" if row.pressure_hpa is not None else "",
                f"{row.gas_res_ohm:.1f}",
                f"{dev_pct:.1f}",
            ]
            + weight_cols
        )

        if idx % chunk_size == 0:
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)

    remainder = output.getvalue()
    if remainder:
        yield remainder
