"""Unit tests for Phase 9: Interactive Web Dashboard (Exhibition & Digital Twin UI)."""

import pytest
from fastapi.testclient import TestClient
from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_serve_dashboard_html(client):
    """Verify that root endpoint serves index.html with all required interactive sections."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    html = response.text

    # Brand & header
    assert "Post-Harvest Spoilage Prediction" in html
    assert "Sell-First Priority & Retail Loss Prevention Advisor" in html

    # Core value components
    assert "Sell-First Inventory Leaderboard" in html
    assert "leaderboard-cards" in html

    # Digital twin judge controls
    assert "Digital Twin Controls" in html
    assert "slider-temp" in html
    assert "slider-rh" in html

    # Charts & modal
    assert "climateChart" in html
    assert "weightChart" in html
    assert "email-modal" in html


def test_serve_static_assets(client):
    """Verify static assets (CSS and JS) are served correctly."""
    css_res = client.get("/static/style.css")
    assert css_res.status_code == 200
    assert "text/css" in css_res.headers["content-type"]
    assert "--primary" in css_res.text

    js_res = client.get("/static/app.js")
    assert js_res.status_code == 200
    assert "javascript" in js_res.headers["content-type"]
    assert "renderLeaderboard" in js_res.text
