"""Pure in-memory session store for Section A (Live Hardware Spoilage Tester).

Keeps all Section A bench-test packets, uploaded photos, and immediate spoilage
evaluations strictly in memory without touching `data/spoilage.db` or
`data/sim_replay.db`.
"""

from collections import deque
from datetime import datetime, timezone
from pathlib import Path
import threading
import uuid
from typing import Any, Deque, Dict, List, Optional

from PIL import Image

from backend import fusion, schemas
from backend.config import settings

TMP_HW_DIR = Path(__file__).resolve().parent.parent / "data" / "demo_hw_tmp"
TMP_HW_DIR.mkdir(parents=True, exist_ok=True)


class HardwareTestSessionStore:
    """Thread-safe in-memory state for a single live hardware bench-test session."""

    MAX_READINGS = 50
    MIN_WEIGHT_RATE_WINDOW_SEC = 3600.0  # Require >= 1h before extrapolating %/day

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.session_id: str = uuid.uuid4().hex[:12]
        self.started_at: datetime = datetime.now(timezone.utc)
        self.last_updated: Optional[datetime] = None
        self.source_mode: str = "idle"  # idle | usb_serial | virtual_cli | virtual_ui
        self.serial_status: Dict[str, Any] = {
            "connected": False,
            "port": None,
            "baud": 115200,
            "last_packet_ts": None,
            "parse_errors": 0,
            "packets_received": 0,
        }
        self.readings: Deque[Dict[str, Any]] = deque(maxlen=self.MAX_READINGS)
        self.gas_history: Deque[float] = deque(maxlen=self.MAX_READINGS)
        self.initial_weight_g: Optional[float] = None
        self.latest_image_path: Optional[Path] = None
        self.latest_image_ts: Optional[datetime] = None
        self.latest_vision: Optional[Dict[str, Any]] = None
        self.latest_prediction: Optional[Dict[str, Any]] = None
        self.environment_only: Optional[Dict[str, Any]] = None

    def _compute_weight_loss_rate(self) -> Optional[float]:
        """Compute %/day only when enough elapsed window exists to avoid HX711 jitter spikes."""
        if len(self.readings) < 2 or not self.initial_weight_g or self.initial_weight_g <= 0:
            return None
        first = self.readings[0]
        last = self.readings[-1]
        t0 = datetime.fromisoformat(first["ts"])
        t1 = datetime.fromisoformat(last["ts"])
        dt_sec = (t1 - t0).total_seconds()
        if dt_sec < self.MIN_WEIGHT_RATE_WINDOW_SEC:
            return None
        loss_diff = float(last["weight_loss_pct"]) - float(first["weight_loss_pct"])
        rate = (loss_diff / dt_sec) * 86400.0
        return round(max(0.0, rate), 2)

    def _recompute_prediction_locked(self) -> None:
        """Recompute immediate single-batch fusion evaluation from current in-memory state."""
        latest_reading = self.readings[-1] if self.readings else None
        has_telemetry = latest_reading is not None
        has_vision = self.latest_vision is not None

        if not has_telemetry and not has_vision:
            self.latest_prediction = None
            self.environment_only = None
            return

        temp_c = latest_reading["temp_c"] if has_telemetry else None
        pressure_hpa = latest_reading.get("pressure_hpa") if has_telemetry else None
        gas_res = latest_reading["gas_res_ohm"] if has_telemetry else None
        last_telemetry_ts = (
            datetime.fromisoformat(latest_reading["ts"]) if has_telemetry else None
        )

        baseline_ohm, baseline_source = fusion.compute_dynamic_gas_baseline(
            list(self.gas_history)
        )
        gas_status = fusion.classify_gas_status(gas_res, baseline_ohm)
        loss_rate = self._compute_weight_loss_rate()

        stage = self.latest_vision["ripeness_stage"] if has_vision else None
        pred = fusion.predict_batch_shelf_life(
            batch_id="HW-LIVE-1",
            ripeness_stage=stage,
            temp_c=temp_c,
            pressure_hpa=pressure_hpa,
            gas_res_ohm=gas_res,
            daily_weight_loss_pct=loss_rate,
            r_baseline_ohm=baseline_ohm,
            last_telemetry_time=last_telemetry_ts,
            last_vision_time=self.latest_image_ts,
            data_source="live",
        )

        env_summary = fusion.compute_environment_only_summary(
            temp_c=temp_c,
            pressure_hpa=pressure_hpa,
            gas_res_ohm=gas_res,
            daily_weight_loss_pct=loss_rate,
            r_baseline_ohm=baseline_ohm,
        )
        self.environment_only = (
            {
                "temperature_factor": env_summary["temperature_factor"],
                "pressure_hpa": env_summary["pressure_hpa"],
                "transpiration_factor": env_summary["transpiration_factor"],
                "voc_factor": env_summary["voc_factor"],
                "total_decay_multiplier": env_summary["total_decay_multiplier"],
                "env_baseline_rsl_days": env_summary["env_baseline_rsl_days"],
                "baseline_ohm": baseline_ohm,
                "baseline_source": baseline_source,
                "air_quality": gas_status["air_quality"],
                "gas_deviation_pct": gas_status["deviation_pct"],
                "weight_loss_rate_pct_day": loss_rate,
            }
            if has_telemetry
            else None
        )

        self.latest_prediction = {
            **pred.model_dump(),
            "air_quality": gas_status["air_quality"],
            "gas_deviation_pct": gas_status["deviation_pct"],
            "baseline_ohm": baseline_ohm,
            "baseline_source": baseline_source,
        }

    def record_telemetry(
        self,
        temp_c: float,
        gas_res_ohm: float,
        weight_g: float,
        pressure_hpa: Optional[float] = None,
        source_mode: str = "usb_serial",
        ts: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Validate, store in rolling memory buffer, and re-evaluate spoilage."""
        now_ts = ts or datetime.now(timezone.utc)
        if now_ts.tzinfo is None:
            now_ts = now_ts.replace(tzinfo=timezone.utc)

        # Reuse strict schema validation & HX711 tare clamping
        validated_amb = schemas.AmbientTelemetry(
            ts=now_ts,
            temp_c=temp_c,
            pressure_hpa=pressure_hpa,
            gas_res_ohm=gas_res_ohm,
            source="live",
        )
        validated_weight = schemas.BatchWeight(
            batch_id="HW-LIVE-1",
            ts=now_ts,
            weight_g=weight_g,
        )

        with self._lock:
            if self.initial_weight_g is None and validated_weight.weight_g > 0:
                self.initial_weight_g = validated_weight.weight_g

            loss_pct = 0.0
            if self.initial_weight_g and self.initial_weight_g > 0:
                loss_pct = round(
                    max(
                        0.0,
                        ((self.initial_weight_g - validated_weight.weight_g) / self.initial_weight_g)
                        * 100.0,
                    ),
                    2,
                )

            entry = {
                "ts": now_ts.isoformat(),
                "temp_c": round(float(validated_amb.temp_c), 2),
                "pressure_hpa": round(float(validated_amb.pressure_hpa), 1) if validated_amb.pressure_hpa is not None else None,
                "gas_res_ohm": round(float(validated_amb.gas_res_ohm), 1),
                "weight_g": round(float(validated_weight.weight_g), 1),
                "weight_loss_pct": loss_pct,
                "source_mode": source_mode,
            }
            self.readings.append(entry)
            self.gas_history.append(float(validated_amb.gas_res_ohm))
            self.source_mode = source_mode
            self.last_updated = now_ts
            if source_mode == "usb_serial":
                self.serial_status["connected"] = True
                self.serial_status["last_packet_ts"] = now_ts.isoformat()
                self.serial_status["packets_received"] += 1

            self._recompute_prediction_locked()
            return self._snapshot_locked()

    def record_image(
        self,
        image_bytes: bytes,
        classifier: Any,
        source_mode: str = "usb_serial",
        filename: str = "frame.jpg",
    ) -> Dict[str, Any]:
        """Classify an incoming single-batch frame and update immediate spoilage evaluation."""
        now_ts = datetime.now(timezone.utc)
        ext = Path(filename).suffix.lower() if filename else ".jpg"
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"

        with self._lock:
            dest = TMP_HW_DIR / f"hw_{self.session_id}_latest{ext}"
            dest.write_bytes(image_bytes)

            with Image.open(dest) as pil_img:
                rgb_img = pil_img.convert("RGB")
                classification = classifier.classify_image(rgb_img)

            self.latest_image_path = dest
            self.latest_image_ts = now_ts
            self.latest_vision = {
                "ts": now_ts.isoformat(),
                "ripeness_stage": float(classification["ripeness_stage"]),
                "stage_label": classification.get("stage_label", "Unknown"),
                "confidence": float(classification.get("confidence", 0.0)),
                "brown_spot_ratio": float(classification.get("brown_spot_ratio", 0.0)),
                "model_version": classification.get("model_version"),
                "inference_source": classification.get("inference_source"),
                "confidence_label": classification.get("confidence_label"),
                "top_class": classification.get("top_class"),
                "top_class_prob": classification.get("top_class_prob"),
                "stage_uncertainty": classification.get("stage_uncertainty"),
                "color_breakdown": classification.get("color_breakdown") or {},
                "vision_only_rsl_days": fusion.compute_vision_only_rsl(
                    classification.get("ripeness_stage")
                ),
            }
            self.source_mode = source_mode
            self.last_updated = now_ts
            if source_mode == "usb_serial":
                self.serial_status["connected"] = True
                self.serial_status["last_packet_ts"] = now_ts.isoformat()

            self._recompute_prediction_locked()
            return self._snapshot_locked()

    def update_serial_status(
        self,
        connected: bool,
        port: Optional[str] = None,
        baud: int = 115200,
        parse_errors: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Update serial bridge connection telemetry."""
        with self._lock:
            self.serial_status["connected"] = bool(connected)
            if port is not None:
                self.serial_status["port"] = port
            self.serial_status["baud"] = int(baud)
            if parse_errors is not None:
                self.serial_status["parse_errors"] = int(parse_errors)
            if connected and self.source_mode == "idle":
                self.source_mode = "usb_serial"
            return dict(self.serial_status)

    def get_latest_image_path(self) -> Optional[Path]:
        with self._lock:
            if self.latest_image_path and self.latest_image_path.exists():
                return self.latest_image_path
            return None

    def _snapshot_locked(self) -> Dict[str, Any]:
        latest_reading = self.readings[-1] if self.readings else None
        has_image = bool(self.latest_image_path and self.latest_image_path.exists())
        return {
            "mode": "demo_hardware",
            "banner": "DEMO · LIVE HARDWARE TESTER (SINGLE BATCH · EPHEMERAL)",
            "session_id": self.session_id,
            "started_at": self.started_at.isoformat(),
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
            "source_mode": self.source_mode,
            "serial_status": dict(self.serial_status),
            "initial_weight_g": self.initial_weight_g,
            "latest_reading": latest_reading,
            "readings_count": len(self.readings),
            "readings": list(self.readings),
            "latest_vision": self.latest_vision,
            "environment_only": self.environment_only,
            "latest_prediction": self.latest_prediction,
            "has_image": has_image,
            "image_url": (
                f"/api/demo/hardware/image/latest?v={int(self.latest_image_ts.timestamp() * 1000)}"
                if has_image and self.latest_image_ts
                else None
            ),
        }

    def get_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return self._snapshot_locked()

    def reset(self) -> Dict[str, Any]:
        """Clear all in-memory test data and temporary frame files."""
        with self._lock:
            if self.latest_image_path and self.latest_image_path.exists():
                try:
                    self.latest_image_path.unlink()
                except OSError:
                    pass
            self.session_id = uuid.uuid4().hex[:12]
            self.started_at = datetime.now(timezone.utc)
            self.last_updated = None
            self.source_mode = "idle"
            self.readings.clear()
            self.gas_history.clear()
            self.initial_weight_g = None
            self.latest_image_path = None
            self.latest_image_ts = None
            self.latest_vision = None
            self.environment_only = None
            self.latest_prediction = None
            self.serial_status["packets_received"] = 0
            self.serial_status["parse_errors"] = 0
            return self._snapshot_locked()


hardware_session_store = HardwareTestSessionStore()
