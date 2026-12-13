"""Unit tests for SellFirst Landing Page (/), Core Dashboard (/app), and Demonstration Suite (/demo/hardware, /demo/sim)."""

import pytest
from fastapi.testclient import TestClient
from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_serve_cinematic_landing_page(client):
    """Verify / serves the cinematic SellFirst landing page with clean suite links and zero Core API calls."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    assert 'Sell<em class="wordmark-accent">First</em>' in html
    assert "<title>SellFirst —" in html
    assert '/assets/favicon.svg' in html
    assert "brand-mark" not in html
    assert 'data-zone="public"' in html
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

    landing_js = client.get("/landing/landing.js").text
    assert "/api/ambient" not in landing_js


def test_serve_vendor_dashboard_app(client):
    """Verify /login and /app serve the Core Product portal, /app.html redirects 302 -> /app, and zero demo/public leaks."""
    login_res = client.get("/login")
    assert login_res.status_code == 200
    assert "<title>SellFirst — Vendor Login</title>" in login_res.text
    assert 'Sell<em class="wordmark-accent">First</em>' in login_res.text
    assert '/assets/favicon.svg' in login_res.text
    assert "brand-mark" not in login_res.text
    assert "CORE PRODUCT" in login_res.text
    assert 'data-zone="auth"' in login_res.text
    assert "/demo/hardware" not in login_res.text
    assert "/demo/sim" not in login_res.text

    legacy_redir = client.get("/app.html", follow_redirects=False)
    assert legacy_redir.status_code == 302
    assert legacy_redir.headers["location"] == "/app"

    response = client.get("/app")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    assert "<title>SellFirst — Dashboard</title>" in html
    assert 'Sell<em class="wordmark-accent">First</em>' in html
    assert '/assets/favicon.svg' in html
    assert "brand-mark" not in html
    assert "dashboard-body" in html
    assert 'data-zone="app"' in html
    assert "mockData.js" not in html
    assert "/demo/hardware" not in html
    assert "/demo/sim" not in html
    assert 'href="/"' not in html
    assert 'href="#/"' in html
    assert 'href="/api/v1/telemetry/export/csv"' in html
    assert 'data-route="/settings"' in html


def test_serve_demo_suite_pages_and_redirect(client):
    """Verify /demo redirects to /demo/sim and Section A & B share the 2-mode demo switcher."""
    redir = client.get("/demo", follow_redirects=False)
    assert redir.status_code in (302, 307)
    assert redir.headers["location"] == "/demo/sim"

    hw_res = client.get("/demo/hardware")
    assert hw_res.status_code == 200
    assert "<title>SellFirst — Live Hardware Tester</title>" in hw_res.text
    assert 'Sell<em class="wordmark-accent">First</em>' in hw_res.text
    assert '/assets/favicon.svg' in hw_res.text
    assert "brand-mark" not in hw_res.text
    assert 'data-zone="demo"' in hw_res.text
    assert "DEMO · LIVE HARDWARE TESTER" in hw_res.text
    assert "/static/js/demo_hardware.js" in hw_res.text
    assert "Live Hardware" in hw_res.text and "Dataset Simulator" in hw_res.text
    assert 'href="/"' in hw_res.text
    assert 'href="/app"' not in hw_res.text and 'href="/login"' not in hw_res.text

    sim_res = client.get("/demo/sim")
    assert sim_res.status_code == 200
    assert "<title>SellFirst — Accelerated Simulation</title>" in sim_res.text
    assert 'Sell<em class="wordmark-accent">First</em>' in sim_res.text
    assert '/assets/favicon.svg' in sim_res.text
    assert "brand-mark" not in sim_res.text
    assert 'data-zone="demo"' in sim_res.text
    assert "DEMO · ACCELERATED SIMULATION" in sim_res.text
    assert "/static/js/demo_sim.js" in sim_res.text
    assert "Live Hardware" in sim_res.text and "Dataset Simulator" in sim_res.text
    assert 'href="/"' in sim_res.text
    assert 'href="/app"' not in sim_res.text and 'href="/login"' not in sim_res.text


def test_serve_design_spec_assets(client):
    """Verify shared, landing, and demo suite assets load cleanly and mockData.js is gone."""
    assets = [
        "/shared/tokens.css",
        "/shared/theme.css",
        "/shared/motion.js",
        "/shared/layout_shell.js",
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
        "/assets/favicon.svg",
        "/favicon.ico",
    ]
    for path in assets:
        res = client.get(path)
        assert res.status_code == 200, f"Failed to load {path}"

    shell_js = client.get("/shared/layout_shell.js").text
    assert 'BRAND_NAME = "SellFirst"' in shell_js
    assert 'wordmark-accent' in shell_js
    assert 'brand-mark' not in shell_js
    assert client.get("/static/js/mockData.js").status_code == 404
    assert "MOCK_STORE" not in client.get("/static/js/api.js").text


def test_vendor_product_api_endpoints(client):
    """Verify vendor product API contract endpoints."""
    assert client.get("/api/ranking").status_code == 200
    assert "air_quality" in client.get("/api/ambient").json()
    assert "mode" in client.get("/api/meta").json()
    assert isinstance(client.get("/api/alerts").json(), list)


def test_no_cache_headers_and_cache_busting_params(client):
    """Verify HTML, JS, CSS, and static mounts return strict no-cache headers and ?v= query strings."""
    no_cache_routes = [
        "/",
        "/app",
        "/login",
        "/demo/hardware",
        "/demo/sim",
        "/shared/layout_shell.js",
        "/shared/theme.css",
        "/landing/landing.js",
        "/landing/landing.css",
        "/static/css/dashboard.css",
        "/static/css/demo_suite.css",
        "/static/js/app.js",
        "/assets/banana_stage_2.svg",
        "/assets/favicon.svg",
        "/favicon.ico",
    ]
    for path in no_cache_routes:
        res = client.get(path)
        assert res.status_code == 200, f"Unexpected status for {path}"
        assert res.headers.get("cache-control") == "no-store, no-cache, must-revalidate, max-age=0", path
        assert res.headers.get("pragma") == "no-cache", path
        assert res.headers.get("expires") == "0", path

    assert "/shared/theme.css?v=" in client.get("/").text
    assert "/landing/landing.js?v=" in client.get("/").text
    assert "/shared/theme.css?v=" in client.get("/login").text
    assert "/static/css/dashboard.css?v=" in client.get("/app").text
    assert "/shared/layout_shell.js?v=" in client.get("/app").text
    assert "/shared/layout_shell.js?v=" in client.get("/static/js/app.js").text
    assert "/static/css/demo_suite.css?v=" in client.get("/demo/hardware").text
    assert "/static/css/demo_suite.css?v=" in client.get("/demo/sim").text
