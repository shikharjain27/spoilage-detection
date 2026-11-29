"""Unit tests for SELL-FIRST Landing Page (/), Vendor Dashboard (/app.html), and Simulation Lab (/demo)."""

import pytest
from fastapi.testclient import TestClient
from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_serve_cinematic_landing_page(client):
    """Verify / serves the cinematic SELL-FIRST landing page per design-spec.md."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    assert "SELL-FIRST" in html
    assert "KNOW" in html and "WHAT TO" in html and "SELL FIRST" in html
    assert 'id="intro"' in html
    assert 'id="wipe"' in html
    assert 'id="hero-wheel"' in html
    assert 'id="banana-canvas"' in html
    assert 'id="story"' in html
    assert 'href="/app.html"' in html
    assert 'href="/app.html#/sim"' in html


def test_serve_vendor_dashboard_app(client):
    """Verify /app.html serves the calm vendor dashboard."""
    response = client.get("/app.html")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    assert "SELL-FIRST" in html
    assert "dashboard-body" in html
    assert "lang-toggle" in html
    assert "source-badge" in html
    assert "last-updated-text" in html
    assert 'data-route="/"' in html
    assert 'data-route="/batches"' in html
    assert 'data-route="/alerts"' in html
    assert 'id="nav-sim-item"' in html


def test_demo_redirect_to_simulation_lab(client):
    """Verify /demo redirects to /app.html#/sim."""
    response = client.get("/demo", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"] == "/app.html#/sim"


def test_serve_design_spec_assets(client):
    """Verify all shared, landing, dashboard, and SVG assets load cleanly."""
    assets = [
        "/shared/tokens.css",
        "/shared/motion.js",
        "/shared/banana3d.js",
        "/landing/landing.css",
        "/landing/landing.js",
        "/static/css/dashboard.css",
        "/static/js/app.js",
        "/static/js/i18n.js",
        "/static/js/mockData.js",
        "/static/js/api.js",
        "/assets/banana_stage_2.svg",
    ]
    for path in assets:
        res = client.get(path)
        assert res.status_code == 200, f"Failed to load {path}"


def test_vendor_product_api_endpoints(client):
    """Verify vendor product API contract endpoints."""
    assert client.get("/api/ranking").status_code == 200
    assert "air_quality" in client.get("/api/ambient").json()
    assert "mode" in client.get("/api/meta").json()
    assert isinstance(client.get("/api/alerts").json(), list)
    assert client.post("/api/sim/control", json={"temp_c": 30, "rh_pct": 75, "speed": 10}).status_code == 200
