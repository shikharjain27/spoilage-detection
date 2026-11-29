"""Unit tests for the separated Vendor Product UI (/) and Independent Demo Section (/demo)."""

import pytest
from fastapi.testclient import TestClient
from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_serve_product_landing_page(client):
    """Verify that / serves the vendor-focused Sell-First Advisor without demo clutter."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    # Global product chrome
    assert "Sell-First Advisor" in html
    assert "lang-toggle" in html
    assert "source-badge" in html
    assert "last-updated-text" in html

    # Single button leading to independent demo section
    assert 'href="/demo"' in html
    assert "btn-demo-mode" in html

    # Product navigation (Home, Batches, Alerts only)
    assert 'data-route="home"' in html
    assert 'data-route="batches"' in html
    assert 'data-route="alerts"' in html
    assert "sim-day-slider" not in html  # Demo controls must NOT be on the product page


def test_serve_independent_demo_page(client):
    """Verify that /demo serves the independent Dual-Track Demo & Simulation Lab."""
    response = client.get("/demo")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    assert "Simulation: not live data" in html
    assert "sim-play-btn" in html
    assert "sim-day-slider" in html
    assert "sim-temp-slider" in html
    assert "sim-rh-slider" in html
    assert "sim-add-virtual-btn" in html
    assert 'href="/"' in html  # Back to Product link


def test_serve_modular_static_assets(client):
    """Verify modular CSS, JS, and SVG assets are served cleanly."""
    assets = [
        "/static/css/app.css",
        "/static/js/i18n.js",
        "/static/js/mockData.js",
        "/static/js/api.js",
        "/static/js/product.js",
        "/static/js/demo.js",
        "/static/assets/banana_stage_2.svg",
    ]
    for path in assets:
        res = client.get(path)
        assert res.status_code == 200, f"Failed to load {path}"


def test_vendor_product_api_endpoints(client):
    """Verify the new vendor-facing product API contract endpoints."""
    ranking = client.get("/api/ranking")
    assert ranking.status_code == 200
    assert isinstance(ranking.json(), list)

    ambient = client.get("/api/ambient")
    assert ambient.status_code == 200
    assert "air_quality" in ambient.json()

    meta = client.get("/api/meta")
    assert meta.status_code == 200
    assert "mode" in meta.json()

    alerts = client.get("/api/alerts")
    assert alerts.status_code == 200
    assert isinstance(alerts.json(), list)

    sim_ctrl = client.post("/api/sim/control", json={"temp_c": 30, "rh_pct": 75, "speed": 10})
    assert sim_ctrl.status_code == 200
