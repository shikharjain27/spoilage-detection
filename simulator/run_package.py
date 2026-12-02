"""Swappable Raw Run Package & Tick-by-Tick Replay Engine for Section B.

Packages multi-day raw sensor logs + real held-out Chuquimarca banana photos into
`data/runs/<run_id>/manifest.json` (containing raw inputs only, zero pre-computed
predictions) and executes each replay tick through the live Vision, Fusion,
Ranking, and Simulated-Clock Alert pipeline inside `data/sim_replay.db`.
"""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
import zlib

from PIL import Image
from sqlalchemy.orm import Session

from backend import fusion, notifier
from backend.config import settings
from backend.sim_database import (
    SimAmbientTelemetry,
    SimBatch,
    SimGasBaseline,
    SimNotificationLog,
    SimPrediction,
    SimRunState,
    SimVisionAssessment,
    SimWeightReading,
    reset_sim_tables,
)
from simulator.image_replay import (
    DATASET_BASE,
    SPLIT_MANIFEST_PATH,
    apply_temporal_smoothing,
    classify_replayed_frame,
    generate_synthetic_banana_frame,
)
from simulator.sensor_sim import AmbientSensorSimulator
from simulator.weight_sim import MultiBatchWeightSimulator

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = REPO_ROOT / "data" / "runs"
RUNS_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_RUN_ID = "chuquimarca_5day"
MAX_LIVE_DEMO_SMTP_PER_RUN = 2

_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def validate_run_id(run_id: str) -> str:
    if not _SAFE_ID_RE.match(run_id or ""):
        raise ValueError(f"Invalid run_id '{run_id}'")
    return run_id


def _load_held_out_pool() -> Dict[str, List[Path]]:
    """Load real Chuquimarca held-out test images grouped by class (zero train leakage)."""
    pool: Dict[str, List[Path]] = {
        "Class A": [],
        "Class B": [],
        "Class C": [],
        "Class D": [],
    }
    if not SPLIT_MANIFEST_PATH.exists() or not DATASET_BASE.exists():
        return pool
    try:
        manifest = json.loads(SPLIT_MANIFEST_PATH.read_text(encoding="utf-8"))
        for rel in manifest.get("held_out_test_rel_paths", []):
            full = DATASET_BASE / rel
            if full.exists():
                cls_name = Path(rel).parent.name
                if cls_name in pool:
                    pool[cls_name].append(full)
        for cls_name in pool:
            pool[cls_name].sort()
    except Exception:
        pass
    return pool


def _pick_held_out_frame(
    pool: Dict[str, List[Path]],
    batch_id: str,
    tick_idx: int,
    target_stage: float,
) -> Optional[Path]:
    if target_stage < 2.2:
        cls_name = "Class A"
    elif target_stage < 3.8:
        cls_name = "Class B"
    elif target_stage < 5.6:
        cls_name = "Class C"
    else:
        cls_name = "Class D"

    candidates = pool.get(cls_name, [])
    if not candidates:
        return None
    seed_offset = zlib.crc32(batch_id.encode("utf-8")) % len(candidates)
    return candidates[(seed_offset + tick_idx) % len(candidates)]


def generate_default_run_package(
    run_id: str = DEFAULT_RUN_ID,
    days: int = 5,
    step_hours: int = 3,
) -> Path:
    """Create a self-contained raw run package (`manifest.json` + real JPEGs) with zero precomputed predictions."""
    validate_run_id(run_id)
    run_dir = RUNS_DIR / run_id
    images_dir = run_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = run_dir / "manifest.json"

    start_time = datetime(2026, 11, 12, 6, 0, tzinfo=timezone.utc)
    sensor_sim = AmbientSensorSimulator(start_time=start_time, time_multiplier=1.0)
    weight_sim = MultiBatchWeightSimulator(start_time=start_time)
    held_out_pool = _load_held_out_pool()

    batch_specs = {
        "B1": {"name": "Robusta Crate (Normal)", "initial_weight_g": 1050.0, "init_stage": 2.0},
        "B2": {"name": "Cavendish Crate (High Loss)", "initial_weight_g": 1200.0, "init_stage": 3.8},
        "B3": {"name": "Grand Naine (Firm Green)", "initial_weight_g": 950.0, "init_stage": 1.4},
    }

    checkpoints: List[Dict[str, Any]] = []
    total_hours = days * 24

    for tick_idx, hour_idx in enumerate(range(0, total_hours + 1, step_hours)):
        sim_time = start_time + timedelta(hours=hour_idx)
        elapsed_days = round(hour_idx / 24.0, 2)

        sensor_sim.simulated_time = sim_time
        ambient = sensor_sim.step(real_dt_seconds=0)
        weights = weight_sim.step(sim_time, temp_c=ambient.temp_c)
        weight_map = {w.batch_id: w.weight_g for w in weights}

        batch_inputs: Dict[str, Any] = {}
        for b_id, spec in batch_specs.items():
            # Expected biological progression solely for picking the corresponding chronological photo
            decay_mult = 2.0 ** ((ambient.temp_c - 20.0) / 10.0)
            approx_stage = min(7.0, spec["init_stage"] + 0.72 * decay_mult * elapsed_days)

            img_filename = f"{b_id}_tick_{tick_idx:03d}.jpg"
            dest_img = images_dir / img_filename
            if not dest_img.exists():
                src_frame = _pick_held_out_frame(held_out_pool, b_id, tick_idx, approx_stage)
                if src_frame is not None and src_frame.exists():
                    with Image.open(src_frame) as im:
                        im.convert("RGB").save(dest_img, "JPEG", quality=88)
                else:
                    synth = generate_synthetic_banana_frame(
                        stage=approx_stage,
                        batch_id=b_id,
                        day=int(elapsed_days),
                    )
                    synth.save(dest_img, "JPEG", quality=88)

            batch_inputs[b_id] = {
                "weight_g": round(float(weight_map.get(b_id, spec["initial_weight_g"])), 1),
                "image_file": img_filename,
            }

        checkpoints.append({
            "tick_idx": tick_idx,
            "hour_offset": hour_idx,
            "elapsed_days": elapsed_days,
            "timestamp": sim_time.isoformat(),
            "ambient": {
                "temp_c": round(float(ambient.temp_c), 2),
                "rh_pct": round(float(ambient.rh_pct), 2),
                "gas_res_ohm": round(float(ambient.gas_res_ohm), 1),
            },
            "batches": batch_inputs,
        })

    manifest = {
        "run_id": run_id,
        "title": "5-Day Multi-Batch Cavendish & Robusta Replay",
        "description": "Raw multi-batch sensor logs paired with held-out Chuquimarca banana ripening photos.",
        "duration_days": days,
        "step_hours": step_hours,
        "total_ticks": len(checkpoints),
        "batches": {
            b_id: {"name": spec["name"], "initial_weight_g": spec["initial_weight_g"]}
            for b_id, spec in batch_specs.items()
        },
        "checkpoints": checkpoints,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path


def ensure_default_run_package() -> Path:
    default_manifest = RUNS_DIR / DEFAULT_RUN_ID / "manifest.json"
    if not default_manifest.exists():
        return generate_default_run_package()
    return default_manifest


def list_available_runs() -> List[Dict[str, Any]]:
    """Return metadata summaries for all raw replay packages in `data/runs/`."""
    ensure_default_run_package()
    runs: List[Dict[str, Any]] = []
    for sub in sorted(RUNS_DIR.iterdir()):
        manifest_file = sub / "manifest.json"
        if sub.is_dir() and manifest_file.exists():
            try:
                data = json.loads(manifest_file.read_text(encoding="utf-8"))
                runs.append({
                    "run_id": data.get("run_id", sub.name),
                    "title": data.get("title", sub.name),
                    "description": data.get("description", ""),
                    "duration_days": data.get("duration_days", 0),
                    "total_ticks": len(data.get("checkpoints", [])),
                    "batch_count": len(data.get("batches", {})),
                })
            except Exception:
                continue
    return runs


def load_run_manifest(run_id: str) -> Dict[str, Any]:
    """Load and validate a raw run package manifest by `run_id`."""
    safe_id = validate_run_id(run_id)
    if safe_id == DEFAULT_RUN_ID:
        ensure_default_run_package()
    manifest_file = RUNS_DIR / safe_id / "manifest.json"
    if not manifest_file.exists():
        raise FileNotFoundError(f"Run package '{safe_id}' not found")
    return json.loads(manifest_file.read_text(encoding="utf-8"))


def resolve_run_image_path(run_id: str, filename: str) -> Path:
    """Safely resolve a photo inside `data/runs/<run_id>/images/`."""
    safe_id = validate_run_id(run_id)
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError("Invalid image filename")
    img_path = (RUNS_DIR / safe_id / "images" / filename).resolve()
    expected_root = (RUNS_DIR / safe_id / "images").resolve()
    if expected_root not in img_path.parents or not img_path.exists():
        raise FileNotFoundError("Replay image not found")
    return img_path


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


def _calculate_sim_weight_loss_rate(db: Session, batch_id: str) -> Optional[float]:
    readings = (
        db.query(SimWeightReading)
        .filter(SimWeightReading.batch_id == batch_id)
        .order_by(SimWeightReading.ts)
        .all()
    )
    if len(readings) < 2:
        return None
    first, last = readings[0], readings[-1]
    t0 = first.ts if first.ts.tzinfo else first.ts.replace(tzinfo=timezone.utc)
    t1 = last.ts if last.ts.tzinfo else last.ts.replace(tzinfo=timezone.utc)
    hours = (t1 - t0).total_seconds() / 3600.0
    if hours <= 0:
        return None
    diff = last.weight_loss_pct - first.weight_loss_pct
    return round(max(0.0, (diff / hours) * 24.0), 2)


def _should_trigger_sim_alert(
    db: Session,
    batch_id: str,
    urgency_level: str,
    sim_ts: datetime,
    sim_cooldown_hours: float = 36.0,
) -> bool:
    """Evaluate cooldown against the simulated timeline clock rather than wall-clock."""
    last_log = (
        db.query(SimNotificationLog)
        .filter(SimNotificationLog.batch_id == batch_id)
        .order_by(SimNotificationLog.sim_ts.desc())
        .first()
    )
    if not last_log:
        return True
    if urgency_level == "CRITICAL" and last_log.urgency_level != "CRITICAL":
        return True
    last_ts = last_log.sim_ts if last_log.sim_ts.tzinfo else last_log.sim_ts.replace(tzinfo=timezone.utc)
    return (sim_ts - last_ts) >= timedelta(hours=sim_cooldown_hours)


def _attempt_limited_demo_smtp(
    state: SimRunState,
    subject: str,
    plain_text: str,
    html_body: str,
) -> str:
    """Send live demo SMTP only when explicitly toggled and strictly capped at 2 emails/run."""
    if not state.live_smtp_enabled:
        return "PREVIEW_INBOX"
    if state.live_smtp_sent_count >= MAX_LIVE_DEMO_SMTP_PER_RUN:
        return "RATE_LIMITED_PREVIEW"

    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    if not (smtp_host and smtp_user and smtp_password and state.demo_recipient_email):
        return "PREVIEW_INBOX"

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[DEMO SIMULATION] {subject}"
        msg["From"] = smtp_user
        msg["To"] = state.demo_recipient_email
        msg.attach(MIMEText(plain_text, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(smtp_host, smtp_port, timeout=5) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, state.demo_recipient_email, msg.as_string())
        state.live_smtp_sent_count += 1
        return "LIVE_SMTP_SENT"
    except Exception:
        return "LIVE_SMTP_FAILED"


def init_run_in_sim_db(
    db: Session,
    run_id: str,
    classifier: Any,
    preserve_settings: bool = False,
) -> Dict[str, Any]:
    """Initialize `data/sim_replay.db` for a run package and evaluate Tick 0."""
    manifest = load_run_manifest(run_id)
    prev_state = db.query(SimRunState).first()
    saved_speed = prev_state.speed_multiplier if (preserve_settings and prev_state) else 10.0
    saved_temp_off = prev_state.temp_offset_c if (preserve_settings and prev_state) else 0.0
    saved_rh_off = prev_state.rh_offset_pct if (preserve_settings and prev_state) else 0.0
    saved_smtp_on = prev_state.live_smtp_enabled if (preserve_settings and prev_state) else False
    saved_recipient = (
        prev_state.demo_recipient_email if (preserve_settings and prev_state) else "vendor@demo.local"
    )

    reset_sim_tables(db)

    state = SimRunState(
        id=1,
        run_id=manifest["run_id"],
        current_tick_idx=-1,
        total_ticks=len(manifest["checkpoints"]),
        status="paused",
        speed_multiplier=saved_speed,
        temp_offset_c=saved_temp_off,
        rh_offset_pct=saved_rh_off,
        live_smtp_enabled=saved_smtp_on,
        demo_recipient_email=saved_recipient,
        live_smtp_sent_count=0,
        updated_at=datetime.now(timezone.utc),
    )
    db.add(state)

    for b_id, spec in manifest["batches"].items():
        db.add(
            SimBatch(
                id=b_id,
                name=spec["name"],
                initial_weight_g=float(spec["initial_weight_g"]),
                status="active",
            )
        )
    db.add(
        SimGasBaseline(
            id=1,
            baseline_ohm=settings.GAS_FALLBACK_BASELINE_OHM,
            baseline_source="burnin_fallback_uncalibrated",
        )
    )
    db.commit()

    if manifest["checkpoints"]:
        step_sim_tick(db, classifier, tick_idx=0)
    return get_sim_snapshot(db)


def step_sim_tick(
    db: Session,
    classifier: Any,
    tick_idx: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute one raw checkpoint through Vision -> Fusion -> Ranking -> Alert Evaluator."""
    state = db.query(SimRunState).first()
    if not state:
        return init_run_in_sim_db(db, DEFAULT_RUN_ID, classifier)

    manifest = load_run_manifest(state.run_id)
    checkpoints = manifest["checkpoints"]
    if not checkpoints:
        return get_sim_snapshot(db)

    target_tick = (state.current_tick_idx + 1) if tick_idx is None else int(tick_idx)
    if target_tick >= len(checkpoints):
        state.status = "completed"
        state.updated_at = datetime.now(timezone.utc)
        db.commit()
        return get_sim_snapshot(db)

    cp = checkpoints[target_tick]
    sim_ts = datetime.fromisoformat(cp["timestamp"])
    if sim_ts.tzinfo is None:
        sim_ts = sim_ts.replace(tzinfo=timezone.utc)

    # Apply optional live what-if perturbation offsets clamped to physical sensor bounds
    amb_raw = cp["ambient"]
    temp_c = round(max(-5.0, min(55.0, float(amb_raw["temp_c"]) + state.temp_offset_c)), 2)
    rh_pct = round(max(5.0, min(98.0, float(amb_raw["rh_pct"]) + state.rh_offset_pct)), 2)
    gas_res_ohm = max(1000.0, float(amb_raw["gas_res_ohm"]))

    db.add(
        SimAmbientTelemetry(
            tick_idx=target_tick,
            ts=sim_ts,
            temp_c=temp_c,
            rh_pct=rh_pct,
            gas_res_ohm=gas_res_ohm,
        )
    )
    db.flush()

    # Dynamic ambient gas baseline update
    all_gas = [
        row.gas_res_ohm
        for row in db.query(SimAmbientTelemetry).order_by(SimAmbientTelemetry.tick_idx).all()
    ]
    baseline_ohm, baseline_src = fusion.compute_dynamic_gas_baseline(all_gas)
    gas_state = db.query(SimGasBaseline).first()
    if gas_state:
        gas_state.baseline_ohm = baseline_ohm
        gas_state.baseline_source = baseline_src
        gas_state.updated_at = datetime.now(timezone.utc)

    batches = db.query(SimBatch).order_by(SimBatch.id).all()
    fusion_results: List[fusion.FusionResult] = []

    for b in batches:
        b_input = cp["batches"].get(b.id)
        if not b_input:
            continue

        weight_g = float(b_input["weight_g"])
        loss_pct = 0.0
        if b.initial_weight_g > 0:
            loss_pct = round(max(0.0, ((b.initial_weight_g - weight_g) / b.initial_weight_g) * 100.0), 2)

        db.add(
            SimWeightReading(
                batch_id=b.id,
                tick_idx=target_tick,
                ts=sim_ts,
                weight_g=weight_g,
                weight_loss_pct=loss_pct,
            )
        )
        db.flush()

        # Live Vision Inference on the real banana photo for this tick
        prev_vision = (
            db.query(SimVisionAssessment)
            .filter(SimVisionAssessment.batch_id == b.id)
            .order_by(SimVisionAssessment.tick_idx.desc())
            .first()
        )
        prev_smoothed = prev_vision.ripeness_stage if prev_vision else None

        img_file = b_input["image_file"]
        img_path = resolve_run_image_path(state.run_id, img_file)
        classification = classify_replayed_frame(img_path, classifier)
        raw_stage = float(classification["ripeness_stage"])
        smoothed_stage = apply_temporal_smoothing(raw_stage, prev_smoothed)

        db.add(
            SimVisionAssessment(
                batch_id=b.id,
                tick_idx=target_tick,
                ts=sim_ts,
                image_rel_path=img_file,
                ripeness_stage=smoothed_stage,
                ripeness_stage_raw=raw_stage,
                confidence=float(classification.get("confidence", 0.9)),
                brown_spot_ratio=float(classification.get("brown_spot_ratio", 0.0)),
                model_version=classification.get("model_version"),
                inference_source=classification.get("inference_source"),
            )
        )

        daily_loss = _calculate_sim_weight_loss_rate(db, b.id)
        res = fusion.predict_batch_shelf_life(
            batch_id=b.id,
            ripeness_stage=smoothed_stage,
            temp_c=temp_c,
            rh_pct=rh_pct,
            gas_res_ohm=gas_res_ohm,
            daily_weight_loss_pct=daily_loss,
            r_baseline_ohm=baseline_ohm,
            last_telemetry_time=sim_ts,
            last_vision_time=sim_ts,
            reference_time=sim_ts,
            data_source="recorded",
        )
        fusion_results.append(res)

    ranked = fusion.rank_batches(fusion_results)
    batch_name_map = {b.id: b.name for b in batches}

    for r in ranked:
        db.add(
            SimPrediction(
                batch_id=r.batch_id,
                tick_idx=target_tick,
                ts=sim_ts,
                predicted_rsl_days=r.predicted_rsl_days,
                urgency_rank=r.urgency_rank,
                urgency_level=r.urgency_level,
                recommendation_code=r.recommendation_code,
                recommendation_text=r.recommendation_text,
                primary_driver=r.primary_driver,
                factor_breakdown_json=json.dumps(r.factor_breakdown),
            )
        )

        # Simulated-clock alert evaluation
        if r.predicted_rsl_days is not None and r.urgency_level in ("CRITICAL", "HIGH"):
            if _should_trigger_sim_alert(db, r.batch_id, r.urgency_level, sim_ts):
                formatted = notifier.format_vendor_alert(
                    batch_id=r.batch_id,
                    batch_name=batch_name_map.get(r.batch_id, r.batch_id),
                    rsl_days=r.predicted_rsl_days,
                    urgency_level=r.urgency_level,
                    recommendation_code=r.recommendation_code,
                    recommendation_text=r.recommendation_text,
                    primary_driver=r.primary_driver,
                    factor_breakdown=r.factor_breakdown,
                )
                delivery = _attempt_limited_demo_smtp(
                    state=state,
                    subject=formatted["subject"],
                    plain_text=formatted["plain_text"],
                    html_body=formatted["html_body"],
                )
                db.add(
                    SimNotificationLog(
                        batch_id=r.batch_id,
                        tick_idx=target_tick,
                        sim_ts=sim_ts,
                        urgency_level=r.urgency_level,
                        subject=formatted["subject"],
                        plain_text=formatted["plain_text"],
                        html_body=formatted["html_body"],
                        recipient=state.demo_recipient_email,
                        delivery_status=delivery,
                    )
                )

    state.current_tick_idx = target_tick
    state.status = "completed" if target_tick >= len(checkpoints) - 1 else state.status
    state.updated_at = datetime.now(timezone.utc)
    db.commit()

    return get_sim_snapshot(db)


def scrub_to_tick(db: Session, classifier: Any, target_tick: int) -> Dict[str, Any]:
    """Rewind/fast-forward cleanly to `target_tick` using memoized vision inference."""
    state = db.query(SimRunState).first()
    if not state:
        state_snap = init_run_in_sim_db(db, DEFAULT_RUN_ID, classifier)
        if target_tick <= 0:
            return state_snap
        state = db.query(SimRunState).first()

    manifest = load_run_manifest(state.run_id)
    max_tick = max(0, len(manifest["checkpoints"]) - 1)
    clamped_tick = max(0, min(max_tick, int(target_tick)))

    if clamped_tick == state.current_tick_idx:
        return get_sim_snapshot(db)

    if clamped_tick < state.current_tick_idx:
        run_id = state.run_id
        init_run_in_sim_db(db, run_id, classifier, preserve_settings=True)
        start_idx = 1
    else:
        start_idx = state.current_tick_idx + 1

    for idx in range(start_idx, clamped_tick + 1):
        step_sim_tick(db, classifier, tick_idx=idx)

    return get_sim_snapshot(db)


def get_sim_snapshot(db: Session) -> Dict[str, Any]:
    """Build complete Section B snapshot strictly from `data/sim_replay.db`."""
    state = db.query(SimRunState).first()
    if not state:
        return {
            "mode": "demo_sim",
            "banner": "DEMO · ACCELERATED SIMULATION (ISOLATED SANDBOX · NOT LIVE VENDOR DATA)",
            "initialized": False,
        }

    manifest = load_run_manifest(state.run_id)
    checkpoints = manifest["checkpoints"]
    curr_tick = max(0, state.current_tick_idx)
    curr_cp = checkpoints[curr_tick] if checkpoints and curr_tick < len(checkpoints) else None

    latest_amb = (
        db.query(SimAmbientTelemetry).order_by(SimAmbientTelemetry.tick_idx.desc()).first()
    )
    gas_state = db.query(SimGasBaseline).first()
    baseline_ohm = (
        gas_state.baseline_ohm
        if (gas_state and gas_state.baseline_ohm)
        else settings.GAS_FALLBACK_BASELINE_OHM
    )
    gas_info = fusion.classify_gas_status(
        latest_amb.gas_res_ohm if latest_amb else None,
        baseline_ohm,
    )

    batches_db = db.query(SimBatch).order_by(SimBatch.id).all()
    ranked_cards: List[Dict[str, Any]] = []

    for b in batches_db:
        latest_w = (
            db.query(SimWeightReading)
            .filter(SimWeightReading.batch_id == b.id)
            .order_by(SimWeightReading.tick_idx.desc())
            .first()
        )
        weight_rows = (
            db.query(SimWeightReading)
            .filter(SimWeightReading.batch_id == b.id)
            .order_by(SimWeightReading.tick_idx.asc())
            .all()
        )
        latest_v = (
            db.query(SimVisionAssessment)
            .filter(SimVisionAssessment.batch_id == b.id)
            .order_by(SimVisionAssessment.tick_idx.desc())
            .first()
        )
        vision_rows = (
            db.query(SimVisionAssessment)
            .filter(SimVisionAssessment.batch_id == b.id)
            .order_by(SimVisionAssessment.tick_idx.asc())
            .all()
        )
        latest_p = (
            db.query(SimPrediction)
            .filter(SimPrediction.batch_id == b.id)
            .order_by(SimPrediction.tick_idx.desc())
            .first()
        )
        pred_rows = (
            db.query(SimPrediction)
            .filter(SimPrediction.batch_id == b.id)
            .order_by(SimPrediction.tick_idx.asc())
            .all()
        )

        days_left = (
            round(float(latest_p.predicted_rsl_days), 1)
            if (latest_p and latest_p.predicted_rsl_days is not None)
            else None
        )
        stage_num = latest_v.ripeness_stage if latest_v else None
        photo_url = (
            f"/api/demo/sim/runs/{state.run_id}/images/{latest_v.image_rel_path}"
            if latest_v
            else "/static/assets/banana_stage_1.svg"
        )

        ranked_cards.append({
            "batch_id": b.id,
            "name": b.name,
            "initial_weight_g": b.initial_weight_g,
            "current_weight_g": latest_w.weight_g if latest_w else b.initial_weight_g,
            "weight_loss_pct": latest_w.weight_loss_pct if latest_w else 0.0,
            "days_left": days_left,
            "urgency_rank": latest_p.urgency_rank if latest_p else 99,
            "urgency_level": latest_p.urgency_level if latest_p else "UNKNOWN",
            "status": _rsl_to_status(days_left),
            "stage": _stage_to_plain_word(stage_num) if stage_num is not None else "Waiting",
            "ripeness_stage_num": round(stage_num, 2) if stage_num is not None else None,
            "confidence": round(latest_v.confidence, 2) if latest_v else None,
            "recommendation_code": latest_p.recommendation_code if latest_p else "HOLD",
            "recommendation_text": latest_p.recommendation_text if latest_p else "",
            "primary_driver": latest_p.primary_driver if latest_p else "",
            "photo_url": photo_url,
            "weight_trend": [w.weight_g for w in weight_rows[-10:]],
            "history": {
                "weight_loss": [{"tick": w.tick_idx, "value": w.weight_loss_pct} for w in weight_rows],
                "days_left": [{"tick": p.tick_idx, "value": p.predicted_rsl_days} for p in pred_rows],
                "photos": [
                    {
                        "tick": v.tick_idx,
                        "stage": round(v.ripeness_stage, 1),
                        "stage_word": _stage_to_plain_word(v.ripeness_stage),
                        "photo_url": f"/api/demo/sim/runs/{state.run_id}/images/{v.image_rel_path}",
                    }
                    for v in vision_rows[-8:]
                ],
            },
        })

    ranked_cards.sort(
        key=lambda x: (
            x["days_left"] is None,
            x["days_left"] if x["days_left"] is not None else float("inf"),
            x["urgency_rank"],
        )
    )

    alert_rows = (
        db.query(SimNotificationLog)
        .order_by(SimNotificationLog.id.desc())
        .limit(50)
        .all()
    )

    amb_rows = (
        db.query(SimAmbientTelemetry).order_by(SimAmbientTelemetry.tick_idx.asc()).all()
    )

    return {
        "mode": "demo_sim",
        "banner": "DEMO · ACCELERATED SIMULATION (ISOLATED SANDBOX · NOT LIVE VENDOR DATA)",
        "initialized": True,
        "run_state": {
            "run_id": state.run_id,
            "title": manifest.get("title", state.run_id),
            "current_tick_idx": state.current_tick_idx,
            "total_ticks": state.total_ticks,
            "elapsed_days": curr_cp["elapsed_days"] if curr_cp else 0.0,
            "hour_offset": curr_cp["hour_offset"] if curr_cp else 0,
            "sim_timestamp": curr_cp["timestamp"] if curr_cp else None,
            "status": state.status,
            "speed_multiplier": state.speed_multiplier,
            "temp_offset_c": state.temp_offset_c,
            "rh_offset_pct": state.rh_offset_pct,
            "live_smtp_enabled": state.live_smtp_enabled,
            "demo_recipient_email": state.demo_recipient_email,
            "live_smtp_sent_count": state.live_smtp_sent_count,
            "live_smtp_max": MAX_LIVE_DEMO_SMTP_PER_RUN,
        },
        "ambient": {
            "temp_c": round(latest_amb.temp_c, 1) if latest_amb else None,
            "rh_pct": round(latest_amb.rh_pct, 1) if latest_amb else None,
            "gas_res_ohm": round(latest_amb.gas_res_ohm, 0) if latest_amb else None,
            "air_quality": gas_info["air_quality"],
            "gas_deviation_pct": gas_info["deviation_pct"],
            "history": [
                {"tick": a.tick_idx, "temp_c": a.temp_c, "rh_pct": a.rh_pct}
                for a in amb_rows
            ],
        },
        "batches": ranked_cards,
        "alerts": [
            {
                "id": a.id,
                "batch_id": a.batch_id,
                "tick_idx": a.tick_idx,
                "sim_ts": a.sim_ts.isoformat(),
                "urgency_level": a.urgency_level,
                "subject": a.subject,
                "plain_text": a.plain_text,
                "html_body": a.html_body,
                "recipient": a.recipient,
                "delivery_status": a.delivery_status,
            }
            for a in alert_rows
        ],
    }
