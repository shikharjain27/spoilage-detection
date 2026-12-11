"""CLI Virtual Hardware Node Emulator for Section A (Unplugged Fallback).

Streams 1 Hz BMP280 + MQ-135 + HX711 packets and periodic banana test frames through the
exact same `/api/demo/hardware/*` endpoints as `tools/serial_bridge.py`.

Usage:
    python -m tools.virtual_hardware_node --stage ripe --temp 29.5 --pressure 1012.5 --weight 1040
"""

import argparse
import io
import logging
import math
from pathlib import Path
import random
import time
from typing import Optional

from PIL import Image
import requests

from simulator.image_replay import ImageReplayEngine, generate_synthetic_banana_frame

logging.basicConfig(level=logging.INFO, format="%(asctime)s [VIRTUAL-HW] %(message)s")
logger = logging.getLogger("virtual_hardware_node")

STAGE_PRESETS = {
    "green": 1.6,
    "yellow": 3.2,
    "ripe": 5.0,
    "overripe": 6.4,
}


def build_sample_frame_bytes(stage_num: float, image_path: Optional[str] = None) -> bytes:
    """Load a user-specified photo, a held-out dataset frame, or a clean fallback JPEG."""
    if image_path and Path(image_path).exists():
        return Path(image_path).read_bytes()

    replay = ImageReplayEngine()
    # Map target stage roughly to day offset for held-out photo lookup
    approx_day = max(0.0, min(6.0, (stage_num - 1.5) * 1.1))
    frame_path = None
    try:
        from datetime import timedelta

        target_ts = replay.start_time + timedelta(days=approx_day)
        cand, _ = replay.get_held_out_frame_for_time("B1", target_ts, temp_c=25.0)
        if cand and Path(cand).exists():
            frame_path = Path(cand)
    except Exception:
        frame_path = None

    if frame_path is not None:
        return frame_path.read_bytes()

    img = generate_synthetic_banana_frame(stage=stage_num, batch_id="HW-SIM", day=int(round(approx_day)))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


def emit_virtual_cycle(
    server_url: str,
    temp_c: float,
    pressure_hpa: float,
    gas_res_ohm: float,
    weight_g: float,
    stage_num: float,
    image_path: Optional[str] = None,
    send_image: bool = True,
) -> None:
    """Send one telemetry packet and optional image frame to Section A endpoints."""
    base = server_url.rstrip("/")
    res_tel = requests.post(
        f"{base}/api/demo/hardware/telemetry",
        json={
            "temp_c": round(temp_c, 2),
            "pressure_hpa": round(pressure_hpa, 1),
            "gas_res_ohm": round(gas_res_ohm, 1),
            "weight_g": round(weight_g, 1),
            "source_mode": "virtual_cli",
        },
        timeout=5.0,
    )
    res_tel.raise_for_status()

    if send_image:
        img_bytes = build_sample_frame_bytes(stage_num=stage_num, image_path=image_path)
        res_img = requests.post(
            f"{base}/api/demo/hardware/image",
            params={"source_mode": "virtual_cli"},
            files={"image": ("virtual_banana.jpg", img_bytes, "image/jpeg")},
            timeout=5.0,
        )
        res_img.raise_for_status()


def run_emulator(
    server_url: str,
    stage_key: str,
    base_temp: float,
    base_pressure: float,
    base_gas: float,
    base_weight: float,
    image_path: Optional[str],
    interval: float,
    count: int,
) -> None:
    """Stream 1 Hz virtual hardware packets until stopped or `count` reached."""
    stage_num = STAGE_PRESETS.get(stage_key, 3.2)
    step = 0
    logger.info(
        "Streaming virtual hardware (stage=%s [%.1f], %.1f°C, %.1f hPa, %.0f Ω, %.1fg) -> %s",
        stage_key,
        stage_num,
        base_temp,
        base_pressure,
        base_gas,
        base_weight,
        server_url,
    )
    try:
        while count <= 0 or step < count:
            temp = base_temp + 0.15 * math.sin(step * 0.25) + random.uniform(-0.05, 0.05)
            pressure = max(950.0, min(1050.0, base_pressure + 0.2 * math.cos(step * 0.15)))
            gas = max(2000.0, base_gas + random.uniform(-350.0, 350.0))
            weight = max(0.0, base_weight - step * 0.02 + random.uniform(-0.2, 0.2))

            emit_virtual_cycle(
                server_url=server_url,
                temp_c=temp,
                pressure_hpa=pressure,
                gas_res_ohm=gas,
                weight_g=weight,
                stage_num=stage_num,
                image_path=image_path,
                send_image=(step % 15 == 0),
            )
            logger.info(
                "Tick %d sent: %.1f°C, %.1f hPa, %.0f Ω, %.1fg%s",
                step + 1,
                temp,
                pressure,
                gas,
                weight,
                " (+frame)" if step % 15 == 0 else "",
            )
            step += 1
            if count <= 0 or step < count:
                time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("Virtual hardware emulator stopped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="1 Hz Virtual Hardware Node for Section A")
    parser.add_argument("--server", default="http://127.0.0.1:8000", help="FastAPI base URL")
    parser.add_argument("--stage", choices=list(STAGE_PRESETS.keys()), default="ripe")
    parser.add_argument("--temp", type=float, default=28.5, help="Base ambient temp (°C, BMP280)")
    parser.add_argument("--pressure", type=float, default=1013.2, help="Base barometric pressure (hPa, BMP280)")
    parser.add_argument("--gas", type=float, default=38000.0, help="Base MQ-135 gas resistance Rs (Ohms)")
    parser.add_argument("--weight", type=float, default=1045.0, help="Base HX711 weight (g)")
    parser.add_argument("--image", default=None, help="Optional path to a custom banana JPEG/PNG")
    parser.add_argument("--interval", type=float, default=1.0, help="Packet interval in seconds (default: 1.0)")
    parser.add_argument("--count", type=int, default=0, help="Number of ticks (0 = run continuously)")
    args = parser.parse_args()
    run_emulator(
        server_url=args.server,
        stage_key=args.stage,
        base_temp=args.temp,
        base_pressure=args.pressure,
        base_gas=args.gas,
        base_weight=args.weight,
        image_path=args.image,
        interval=args.interval,
        count=args.count,
    )


if __name__ == "__main__":
    main()
