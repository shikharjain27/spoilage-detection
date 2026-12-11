"""Unit tests for SELL-FIRST Landing Page (/), Core Dashboard (/app.html), and Demonstration Suite (/demo/hardware, /demo/sim)."""

import pytest
from fastapi.testclient import TestClient
from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_serve_cinematic_landing_page(client):
    """Verify / serves the cinematic SELL-FIRST landing page with clean suite links."""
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
    assert 'href="/login"' in html
    assert 'href="/demo/hardware"' in html
    assert 'href="/demo/sim"' in html
    assert "/app.html#/sim" not in html


def test_serve_vendor_dashboard_app(client):
    """Verify /login and /app serve the Core Product portal without mockData.js or demo links."""
    login_res = client.get("/login")
    assert login_res.status_code == 200
    assert "CORE PRODUCT" in login_res.text
    assert "/demo/hardware" not in login_res.text
    assert "/demo/sim" not in login_res.text

    for path in ("/app", "/app.html"):
        response = client.get(path)
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        html = response.text

        assert "SELL-FIRST" in html
        assert "dashboard-body" in html
        assert "mockData.js" not in html
        assert "/demo/hardware" not in html
        assert "/demo/sim" not in html
        assert 'data-route="/settings"' in html


def test_serve_demo_suite_pages_and_redirect(client):
    """Verify /demo redirects to /demo/sim and Section A & B share the 2-mode demo switcher."""
    redir = client.get("/demo", follow_redirects=False)
    assert redir.status_code in (302, 307)
    assert redir.headers["location"] == "/demo/sim"

    hw_res = client.get("/demo/hardware")
    assert hw_res.status_code == 200
    assert "DEMO · LIVE HARDWARE TESTER" in hw_res.text
    assert "/static/js/demo_hardware.js" in hw_res.text
    assert "Live Hardware" in hw_res.text and "Dataset Simulator" in hw_res.text
    assert 'href="/app"' not in hw_res.text and 'href="/login"' not in hw_res.text

    sim_res = client.get("/demo/sim")
    assert sim_res.status_code == 200
    assert "DEMO · ACCELERATED SIMULATION" in sim_res.text
    assert "/static/js/demo_sim.js" in sim_res.text
    assert "Live Hardware" in sim_res.text and "Dataset Simulator" in sim_res.text
    assert 'href="/app"' not in sim_res.text and 'href="/login"' not in sim_res.text


def test_serve_design_spec_assets(client):
    """Verify shared, landing, and demo suite assets load cleanly and mockData.js is gone."""
    assets = [
        "/shared/tokens.css",
        "/shared/theme.css",
        "/shared/motion.js",
        "/shared/banana3d.js",
        "/landing/landing.css",
        "/landing/landing.js",
        "/static/css/dashboard.css",
        "/static/css/demo_suite.css",
        "/static/js/app.js",
        "/static/js/login.js",
        "/static/js/i18n.js",
        "/static/js/api.js",
        "/static/js/demo_hardware.js",
        "/static/js/demo_sim.js",
        "/assets/banana_stage_2.svg",
    ]
    for path in assets:
        res = client.get(path)
        assert res.status_code == 200, f"Failed to load {path}"

    assert client.get("/static/js/mockData.js").status_code == 404
    assert "MOCK_STORE" not in client.get("/static/js/api.js").text


def test_vendor_product_api_endpoints(client):
    """Verify vendor product API contract endpoints."""
    assert client.get("/api/ranking").status_code == 200
    assert "air_quality" in client.get("/api/ambient").json()
    assert "mode" in client.get("/api/meta").json()
    assert isinstance(client.get("/api/alerts").json(), list)
