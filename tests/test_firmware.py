"""Unit tests for Phase 10: ESP32-CAM Firmware & Hardware Edge Bring-Up."""

import json
from pathlib import Path
import pytest

FIRMWARE_DIR = Path(__file__).resolve().parent.parent / "firmware"


def test_firmware_source_pinout_and_contracts():
    """Verify that firmware/src/main.cpp allocates pins correctly and conforms to data contract."""
    main_cpp = FIRMWARE_DIR / "src" / "main.cpp"
    assert main_cpp.exists(), "firmware/src/main.cpp must exist"

    content = main_cpp.read_text(encoding="utf-8")

    # Pin allocations
    assert "#define I2C_SDA_PIN       13" in content
    assert "#define I2C_SCL_PIN       14" in content
    assert "#define MQ135_ADC_PIN     15" in content
    assert "#define HX711_SHARED_SCK  12" in content
    assert "#define HX711_DOUT_B1     16" in content
    assert "#define HX711_DOUT_B2     1" in content
    assert "#define HX711_DOUT_B3     3" in content

    # MQTT Topics conforming to docs/data-contract.md
    assert "spoilage/ambient/telemetry" in content
    assert "spoilage/%s/weight" in content or "spoilage/B" in content

    # Payload keys (BMP280 + MQ-135, humidity removed)
    assert '"temp_c"' in content
    assert '"pressure_hpa"' in content
    assert '"rh_pct"' not in content
    assert '"gas_res_ohm"' in content
    assert '"batch_id"' in content
    assert '"weight_g"' in content

    # HTTP composite upload endpoint
    assert "/upload/composite" in content


def test_platformio_config():
    """Verify PlatformIO configuration file syntax and required libraries."""
    ini_file = FIRMWARE_DIR / "platformio.ini"
    assert ini_file.exists(), "firmware/platformio.ini must exist"

    content = ini_file.read_text(encoding="utf-8")
    assert "board = esp32cam" in content
    assert "knolleary/PubSubClient" in content
    assert "Adafruit BMP280" in content
    assert "Adafruit BME680" not in content
    assert "bogde/HX711" in content
    assert "ArduinoJson" in content


def test_wokwi_simulation_diagram():
    """Verify that firmware/diagram.json parses as valid JSON and defines valid connections."""
    diagram_file = FIRMWARE_DIR / "diagram.json"
    assert diagram_file.exists(), "firmware/diagram.json must exist"

    data = json.loads(diagram_file.read_text(encoding="utf-8"))
    assert data["editor"] == "wokwi"
    parts = [p["type"] for p in data["parts"]]
    assert "board-esp32-cam" in parts
    assert "wokwi-bmp180" in parts
    assert "wokwi-gas-sensor" in parts
    assert "wokwi-hx711" in parts


def test_wiring_and_flashing_guide():
    """Verify wiring guide existence and key instructions."""
    guide_file = FIRMWARE_DIR.parent / "docs" / "hardware" / "wiring-and-flashing.md"
    assert guide_file.exists(), "docs/hardware/wiring-and-flashing.md must exist"

    content = guide_file.read_text(encoding="utf-8")
    assert "GPIO 13" in content
    assert "GPIO 14" in content
    assert "GPIO 15" in content
    assert "GPIO 12" in content
    assert "Calibration" in content
