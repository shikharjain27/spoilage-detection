"""Async/Background MQTT Ingestion Worker for IoT Telemetry and Load Cell Data.

Subscribes to:
- `spoilage/ambient/telemetry`: Shared ambient temperature, barometric pressure (BMP280), and VOC gas resistance (MQ-135)
- `spoilage/+/weight`: Per-batch weight readings (e.g. `spoilage/B1/weight`)

Persists incoming payloads into SQLite, recalculates shelf-life predictions,
checks vendor notification trigger rules, and broadcasts events to WebSocket clients.
Gracefully handles connection failures when no local Mosquitto broker is active,
and counts/logs invalid MQTT messages without crashing.
"""

import json
import logging
import threading
from typing import Optional, Callable, List, Union
from datetime import datetime, timezone
import paho.mqtt.client as mqtt
from pydantic import ValidationError

from backend.database import SessionLocal
from backend import crud, schemas, fusion, notifier

logger = logging.getLogger("mqtt_listener")


class MQTTIngestionWorker:
    """Manages MQTT connection, subscription, and message routing."""

    def __init__(
        self,
        broker_host: str = "localhost",
        broker_port: int = 1883,
        keepalive: int = 60,
        broadcast_callback: Optional[Callable[[str, dict], None]] = None,
    ):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.keepalive = keepalive
        self.broadcast_callback = broadcast_callback
        self.client: Optional[mqtt.Client] = None
        self.is_connected = False
        self._thread: Optional[threading.Thread] = None
        self._rejected_lock = threading.Lock()
        self._rejected_readings: int = 0

    @property
    def rejected_readings(self) -> int:
        with self._rejected_lock:
            return self._rejected_readings

    def _increment_rejected(self) -> None:
        with self._rejected_lock:
            self._rejected_readings += 1

    def reset_rejected_readings(self) -> None:
        with self._rejected_lock:
            self._rejected_readings = 0

    def start(self):
        """Start the MQTT client in a background thread."""
        try:
            self.client = mqtt.Client(client_id="spoilage_backend_listener")
            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            self.client.on_message = self._on_message

            logger.info("Connecting to MQTT broker at %s:%s...", self.broker_host, self.broker_port)
            self.client.connect_async(self.broker_host, self.broker_port, self.keepalive)
            self.client.loop_start()
        except Exception as e:
            logger.warning("Could not start MQTT client (%s). Running in standalone HTTP/Sim mode.", e)

    def stop(self):
        """Stop the background MQTT listener."""
        if self.client:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:
                pass
            self.is_connected = False

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            logger.info("Connected to MQTT broker.")
            client.subscribe("spoilage/ambient/telemetry")
            client.subscribe("spoilage/+/weight")
        else:
            logger.warning("Failed to connect to MQTT broker with code: %s", rc)

    def _on_disconnect(self, client, userdata, rc):
        self.is_connected = False
        logger.info("Disconnected from MQTT broker.")

    def _on_message(self, client, userdata, msg):
        self.ingest_raw_mqtt_message(msg.topic, msg.payload)

    def ingest_raw_mqtt_message(self, topic: str, raw_payload: Union[bytes, str]) -> bool:
        """Parse, validate, and process raw MQTT bytes/JSON without crashing on invalid messages."""
        try:
            text = raw_payload.decode("utf-8") if isinstance(raw_payload, (bytes, bytearray)) else str(raw_payload)
            payload = json.loads(text)
            if not isinstance(payload, dict):
                raise ValueError("MQTT payload must be a JSON object")
            self.process_payload(topic, payload, enforced_source="live")
            return True
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError) as e:
            self._increment_rejected()
            logger.warning("Rejected invalid MQTT message on topic '%s': %s", topic, e)
            return False
        except Exception as e:
            self._increment_rejected()
            logger.error("Unexpected error rejecting MQTT message on topic '%s': %s", topic, e)
            return False

    def process_payload(
        self,
        topic: str,
        payload: dict,
        enforced_source: Optional[str] = None,
    ):
        """Process incoming JSON payload and update database & predictions."""
        db = SessionLocal()
        try:
            if topic == "spoilage/ambient/telemetry":
                clean_payload = dict(payload)
                if enforced_source is not None:
                    clean_payload["source"] = enforced_source

                telemetry = schemas.AmbientTelemetry(**clean_payload)
                crud.log_ambient_telemetry(db, telemetry)

                data_src = telemetry.source or enforced_source or "live"
                ref_time = telemetry.ts if data_src in ("simulated", "recorded") else None
                self._evaluate_all_batches(
                    db,
                    telemetry.temp_c,
                    telemetry.pressure_hpa,
                    telemetry.gas_res_ohm,
                    reference_time=ref_time,
                    data_source=data_src,
                )

                if self.broadcast_callback:
                    self.broadcast_callback("ambient_telemetry", telemetry.model_dump(mode="json"))

            elif topic.startswith("spoilage/") and topic.endswith("/weight"):
                weight = schemas.BatchWeight(**payload)
                batch = crud.get_batch(db, weight.batch_id)
                if enforced_source == "live" and batch and batch.source_type == "recorded":
                    raise ValueError(
                        f"Batch '{weight.batch_id}' is tagged 'recorded' and cannot be overwritten via live MQTT."
                    )
                crud.log_weight_reading(db, weight)

                latest_ambient = crud.get_latest_ambient(db)
                temp_c = latest_ambient.temp_c if latest_ambient else None
                pressure_hpa = latest_ambient.pressure_hpa if latest_ambient else None
                gas_res = latest_ambient.gas_res_ohm if latest_ambient else None
                data_src = (
                    (latest_ambient.source if latest_ambient and latest_ambient.source else None)
                    or (batch.source_type if batch else "live")
                )
                ref_time = weight.ts if data_src in ("simulated", "recorded") else None

                self._evaluate_single_batch(
                    db,
                    weight.batch_id,
                    temp_c,
                    pressure_hpa,
                    gas_res,
                    reference_time=ref_time,
                    data_source=data_src,
                )

                if self.broadcast_callback:
                    self.broadcast_callback("batch_weight", weight.model_dump(mode="json"))
            else:
                raise ValueError(f"Unsupported MQTT topic '{topic}'")
        finally:
            db.close()

    def _evaluate_all_batches(
        self,
        db,
        temp_c: Optional[float],
        pressure_hpa: Optional[float],
        gas_res: Optional[float],
        reference_time: Optional[datetime] = None,
        data_source: str = "live",
    ):
        """Recalculate predictions for all active batches without fabricating missing signals."""
        batches = crud.get_all_batches(db, status="active")
        latest_ambient = crud.get_latest_ambient(db)
        gas_baseline = crud.get_ambient_gas_baseline(db)
        fusion_results: List[fusion.FusionResult] = []

        for b in batches:
            latest_vision = crud.get_latest_vision(db, b.id)
            stage = latest_vision.ripeness_stage if latest_vision else None
            daily_loss = crud.calculate_weight_loss_rate(db, b.id, hours=48.0)
            batch_source = "recorded" if b.source_type == "recorded" else data_source

            res = fusion.predict_batch_shelf_life(
                batch_id=b.id,
                ripeness_stage=stage,
                temp_c=temp_c,
                pressure_hpa=pressure_hpa,
                gas_res_ohm=gas_res,
                daily_weight_loss_pct=daily_loss,
                r_baseline_ohm=gas_baseline["baseline_ohm"],
                last_telemetry_time=latest_ambient.ts if latest_ambient else None,
                last_vision_time=latest_vision.ts if latest_vision else None,
                reference_time=reference_time,
                data_source=batch_source,
            )
            fusion_results.append(res)

        ranked = fusion.rank_batches(fusion_results)

        now = reference_time or datetime.now(timezone.utc)
        for r in ranked:
            crud.save_prediction(
                db=db,
                batch_id=r.batch_id,
                ts=now,
                predicted_rsl_days=r.predicted_rsl_days,
                urgency_rank=r.urgency_rank,
                recommendation_code=r.recommendation_code,
                recommendation_text=r.recommendation_text,
                primary_driver=r.primary_driver,
                factor_breakdown=r.factor_breakdown,
            )

        notifier.evaluate_and_notify_batches(db, ranked, force_mock=True)

        if self.broadcast_callback:
            self.broadcast_callback("leaderboard_update", [r.model_dump() for r in ranked])

    def _evaluate_single_batch(
        self,
        db,
        batch_id: str,
        temp_c: Optional[float],
        pressure_hpa: Optional[float],
        gas_res: Optional[float],
        reference_time: Optional[datetime] = None,
        data_source: str = "live",
    ):
        """Recalculate predictions for a single batch."""
        self._evaluate_all_batches(
            db,
            temp_c,
            pressure_hpa,
            gas_res,
            reference_time=reference_time,
            data_source=data_source,
        )
