"""USB Serial Bridge for Section A (Live Hardware Spoilage Tester).

Reads newline-delimited JSON packets emitted by the ESP32-CAM (`esp32cam_usb_serial`
PlatformIO environment) over `/dev/ttyUSB*` or `/dev/ttyACM*` and forwards them to
FastAPI's `/api/demo/hardware/*` ingestion endpoints.

Usage:
    python -m tools.serial_bridge --port /dev/ttyUSB0 --server http://127.0.0.1:8000
"""

import argparse
import base64
import glob
import json
import logging
import time
from typing import Any, Dict, Optional, Tuple

import requests
import serial

logging.basicConfig(level=logging.INFO, format="%(asctime)s [SERIAL-BRIDGE] %(message)s")
logger = logging.getLogger("serial_bridge")


def auto_detect_serial_port() -> Optional[str]:
    """Return the first available `/dev/ttyUSB*` or `/dev/ttyACM*` device path."""
    candidates = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"))
    return candidates[0] if candidates else None


def parse_serial_line(raw_line: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """Parse one serial line into `(packet_type, payload)` or `(None, None)` for boot logs."""
    stripped = raw_line.strip()
    if not stripped or not stripped.startswith("{"):
        return None, None

    data = json.loads(stripped)
    if not isinstance(data, dict):
        raise ValueError("Serial packet must be a JSON object")

    pkt_type = data.get("type")
    if pkt_type == "telemetry":
        payload: Dict[str, Any] = {
            "temp_c": float(data["temp_c"]),
            "gas_res_ohm": float(data["gas_res_ohm"]),
            "weight_g": float(data["weight_g"]),
            "source_mode": "usb_serial",
        }
        if data.get("pressure_hpa") is not None:
            payload["pressure_hpa"] = float(data["pressure_hpa"])
        return "telemetry", payload
    if pkt_type == "image":
        if data.get("encoding", "base64") != "base64":
            raise ValueError(f"Unsupported image encoding: {data.get('encoding')}")
        raw_bytes = base64.b64decode(data["data"], validate=True)
        return "image", {
            "bytes": raw_bytes,
            "filename": f"esp32_frame.{data.get('format', 'jpg')}",
            "source_mode": "usb_serial",
        }
    raise ValueError(f"Unknown serial packet type: {pkt_type}")


def forward_packet(server_url: str, pkt_type: str, payload: Dict[str, Any], timeout: float = 5.0) -> None:
    """Forward a parsed serial packet to the Section A FastAPI endpoints."""
    base = server_url.rstrip("/")
    if pkt_type == "telemetry":
        res = requests.post(f"{base}/api/demo/hardware/telemetry", json=payload, timeout=timeout)
        res.raise_for_status()
    elif pkt_type == "image":
        files = {"image": (payload["filename"], payload["bytes"], "image/jpeg")}
        res = requests.post(
            f"{base}/api/demo/hardware/image",
            params={"source_mode": payload.get("source_mode", "usb_serial")},
            files=files,
            timeout=timeout,
        )
        res.raise_for_status()


def report_status(
    server_url: str,
    connected: bool,
    port: Optional[str],
    baud: int,
    parse_errors: int,
) -> None:
    """Send serial connection status heartbeat to Section A backend."""
    try:
        requests.post(
            f"{server_url.rstrip('/')}/api/demo/hardware/status",
            json={
                "connected": connected,
                "port": port,
                "baud": baud,
                "parse_errors": parse_errors,
            },
            timeout=2.5,
        )
    except Exception as exc:
        logger.debug("Status heartbeat failed: %s", exc)


def run_bridge(port: Optional[str], baud: int, server_url: str) -> None:
    """Continuously read serial packets and forward to FastAPI with auto-reconnect."""
    parse_errors = 0
    while True:
        target_port = port or auto_detect_serial_port()
        if not target_port:
            logger.info("No /dev/ttyUSB* or /dev/ttyACM* port found. Retrying in 2s...")
            report_status(server_url, False, None, baud, parse_errors)
            time.sleep(2.0)
            continue

        try:
            logger.info("Opening %s @ %d baud -> %s", target_port, baud, server_url)
            with serial.Serial(target_port, baudrate=baud, timeout=2.0) as ser:
                report_status(server_url, True, target_port, baud, parse_errors)
                while True:
                    raw = ser.readline()
                    if not raw:
                        continue
                    line = raw.decode("utf-8", errors="replace")
                    try:
                        pkt_type, payload = parse_serial_line(line)
                        if pkt_type is None or payload is None:
                            continue
                        forward_packet(server_url, pkt_type, payload)
                        logger.info("Forwarded %s packet", pkt_type)
                    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as err:
                        parse_errors += 1
                        logger.warning("Malformed serial line (%s): %s", err, line[:120].strip())
                        report_status(server_url, True, target_port, baud, parse_errors)
                    except requests.RequestException as req_err:
                        logger.warning("Backend HTTP forward error: %s", req_err)
        except serial.SerialException as ser_err:
            logger.warning("Serial link disconnected (%s). Reconnecting in 2s...", ser_err)
            report_status(server_url, False, target_port, baud, parse_errors)
            time.sleep(2.0)
        except KeyboardInterrupt:
            report_status(server_url, False, target_port, baud, parse_errors)
            logger.info("Serial bridge stopped.")
            break


def main() -> None:
    parser = argparse.ArgumentParser(description="ESP32-CAM USB Serial -> FastAPI Bridge")
    parser.add_argument("--port", default=None, help="Serial device (e.g. /dev/ttyUSB0). Auto-detects if omitted.")
    parser.add_argument("--baud", type=int, default=115200, help="UART baud rate (default: 115200)")
    parser.add_argument("--server", default="http://127.0.0.1:8000", help="FastAPI base URL")
    args = parser.parse_args()
    run_bridge(port=args.port, baud=args.baud, server_url=args.server)


if __name__ == "__main__":
    main()
