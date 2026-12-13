"""Centralized, context-aware layout shells for SELL-FIRST HTML entry points.

Enforces hard domain isolation at the UI shell level across the three zones:
1. Public / Landing (`/` and `/login` auth portal)
2. Demo Sandbox (`/demo/hardware` <-> `/demo/sim` mode switcher; zero `/login` or `/app` links)
3. Authenticated Core Product (`/app`; zero `/demo/*` links, brand stays inside `#/`)
"""

from pathlib import Path
from typing import Dict

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

ASSET_VERSION = "20261213c"
PUBLIC_ASSET_VERSION = ASSET_VERSION
DEMO_ASSET_VERSION = ASSET_VERSION
APP_ASSET_VERSION = ASSET_VERSION

_BRAND_MARK_SVG = """<svg viewBox="0 0 28 28" fill="none">
          <rect x="2" y="2" width="24" height="24" rx="8" fill="currentColor" fill-opacity="0.08" stroke="currentColor" stroke-opacity="0.2"/>
          <path d="M9.5 19.5C9.5 13 13.5 8.5 20 8.5C20 15 16 19.5 9.5 19.5Z" fill="currentColor"/>
          <circle cx="19.5" cy="19" r="2.2" fill="var(--deep)"/>
        </svg>"""


def _brand_lockup(
    href: str,
    aria_label: str,
    extra_classes: str = "",
    extra_attrs: str = "",
) -> str:
    cls = f"brand-lockup {extra_classes}".strip()
    return (
        f'<a href="{href}" class="{cls}" {extra_attrs} aria-label="{aria_label}">\n'
        f'      <span class="brand-mark" aria-hidden="true">\n'
        f"        {_BRAND_MARK_SVG}\n"
        f"      </span>\n"
        f'      <span class="wordmark">SELL-FIRST</span>\n'
        f"    </a>"
    )


def render_public_shell(variant: str = "landing") -> str:
    """Render the Zone 1 (Public / Landing or Core Auth Portal) floating header."""
    if variant == "login":
        brand = _brand_lockup("/", "SELL-FIRST Overview", extra_classes="gauche")
        return f"""<header class="header auth-header-in" id="site-header" data-zone="auth">
    {brand}

    <nav class="nav-center" aria-label="Product navigation">
      <a href="/login" class="nav-link is-active" aria-current="page">Vendor Portal</a>
    </nav>

    <div class="droite">
      <a href="/" class="pillBtn pillBtn--ink pillBtn--cta">
        <span>Back to overview</span>
        <span class="cta-disc" aria-hidden="true">
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path d="M11.5 8H4.5M8 4.5L4.5 8 8 11.5"/>
          </svg>
        </span>
      </a>
    </div>
  </header>"""

    brand = _brand_lockup("/", "SELL-FIRST Home", extra_classes="gauche", extra_attrs='id="brand-wordmark"')
    return f"""<header class="header" id="site-header" data-zone="public">
    {brand}

    <nav class="nav-center" aria-label="Section navigation">
      <a href="#story" class="nav-link">How it works</a>
      <a href="/demo/hardware" class="nav-link" id="nav-demo-hardware">Live Hardware</a>
      <a href="/demo/sim" class="nav-link" id="btn-demo-mode">Dataset Simulator</a>
    </nav>

    <div class="droite">
      <div class="nav-mobile-group" aria-label="Demo modes">
        <a href="/demo/hardware" class="pillBtn pillBtn--glass nav-mobile-demo">Hardware</a>
        <a href="/demo/sim" class="pillBtn pillBtn--glass nav-mobile-demo">Sim</a>
      </div>
      <a href="/login" class="pillBtn pillBtn--ink pillBtn--cta" id="btn-open-dashboard">
        <span>Vendor login</span>
        <span class="cta-disc" aria-hidden="true">
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path d="M4.5 11.5L11.5 4.5M6 4.5h5.5V10"/>
          </svg>
        </span>
      </a>
    </div>
  </header>"""


def render_demo_shell(mode: str) -> str:
    """Render the Zone 2 (Demo Sandbox) shared header, mode switcher, and context banner."""
    if mode not in ("hardware", "sim"):
        raise ValueError(f"Unsupported demo shell mode: {mode}")

    is_hw = mode == "hardware"
    hw_cls = "nav-link is-active" if is_hw else "nav-link"
    sim_cls = "nav-link is-active" if not is_hw else "nav-link"
    hw_cur = ' aria-current="page"' if is_hw else ""
    sim_cur = ' aria-current="page"' if not is_hw else ""

    mob_hw_cls = "mobile-suite-link is-active" if is_hw else "mobile-suite-link"
    mob_sim_cls = "mobile-suite-link is-active" if not is_hw else "mobile-suite-link"

    header_cls = "header" if is_hw else "header sim-enter-header"
    brand = _brand_lockup(
        "/",
        "Exit Demo to SELL-FIRST Home",
        extra_classes="gauche",
        extra_attrs='title="Exit Demo · Back to Home"',
    )

    if is_hw:
        controls = """<button type="button" class="btn-sm btn-sm--ink" id="btn-toggle-drawer" title="Optional manual photo upload and sensor scaling sliders">Manual Input</button>
      <button type="button" class="btn-sm btn-sm--danger" id="btn-reset-hw">Reset</button>"""
        banner_wrap_cls = "demo-banner-wrap"
        banner_cls = "demo-banner demo-banner--compact"
        banner_left = """<span class="mono-tag demo-mode-pill">DEMO · LIVE HARDWARE TESTER</span>
        <span class="link-pill" id="serial-link-pill" title="USB serial connection to ESP32-CAM, BMP280, MQ-135 and HX711">
          <span class="dot" aria-hidden="true"></span>
          <span id="serial-link-text">USB Disconnected</span>
        </span>"""
        banner_right = """<span class="mono-tag tabular" id="hw-source-tag" style="color:var(--muted);">SOURCE: IDLE</span>
        <a href="/" class="btn-sm demo-exit-link" aria-label="Exit demo to home">← Home</a>"""
    else:
        controls = """<select id="sim-run-select" class="header-select" aria-label="Select replay dataset"></select>
      <button type="button" class="btn-sm btn-sm--danger" id="btn-sim-reset">Reset</button>"""
        banner_wrap_cls = "demo-banner-wrap sim-enter"
        banner_cls = "demo-banner"
        banner_left = """<span class="mono-tag demo-mode-pill">DEMO · ACCELERATED SIMULATION</span>
        <span class="card-sub demo-header-hide-mobile" title="Isolated replay in sim_replay.db running live Vision, Fusion, and Ranking">Isolated replay · Live Fusion &amp; Vision</span>"""
        banner_right = """<span class="mono-tag tabular" id="sim-clock-tag">DAY 0.0 / 5.0 · TICK 0</span>
        <a href="/" class="btn-sm demo-exit-link" aria-label="Exit demo to home">← Home</a>"""

    return f"""<header class="{header_cls}" id="site-header" data-zone="demo" data-demo-mode="{mode}">
    {brand}

    <nav class="nav-center" aria-label="Demo mode switcher">
      <a href="/demo/hardware" class="{hw_cls}"{hw_cur}>Live Hardware</a>
      <a href="/demo/sim" class="{sim_cls}"{sim_cur}>Dataset Simulator</a>
    </nav>

    <div class="droite header-control-row">
      {controls}
    </div>
  </header>

  <nav class="mobile-suite-nav" aria-label="Mobile demo mode switcher">
    <div class="mobile-suite-pills mobile-suite-pills--2">
      <a href="/demo/hardware" class="{mob_hw_cls}">Live Hardware</a>
      <a href="/demo/sim" class="{mob_sim_cls}">Dataset Simulator</a>
    </div>
  </nav>

  <div class="{banner_wrap_cls}">
    <div class="{banner_cls}">
      <div class="demo-banner-left">
        {banner_left}
      </div>
      <div class="demo-banner-right">
        {banner_right}
      </div>
    </div>
  </div>"""


def render_app_header() -> str:
    """Render the Zone 3 (Authenticated Core Product) top bar."""
    brand = _brand_lockup(
        "#/",
        "SELL-FIRST Workspace Home",
        extra_attrs='data-nav="/"',
    )
    return f"""<header class="dash-header" id="dash-header" data-zone="app">
    <div class="dash-header-row">
      {brand}

      <div class="dash-actions">
        <div class="lang-toggle" role="group" aria-label="Language">
          <button type="button" class="lang-btn" data-lang="en">EN</button>
          <button type="button" class="lang-btn" data-lang="hi">हि</button>
          <button type="button" class="lang-btn" data-lang="kn">ಕ</button>
        </div>

        <a href="/api/v1/telemetry/export/csv" class="pillBtn dash-action-pill dash-export-link" id="btn-export-csv" data-i18n="btn_export_csv" download>Export CSV</a>

        <button type="button" class="bell-btn" id="btn-bell" data-nav="/alerts" aria-label="Alerts">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>
            <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
          </svg>
          <span id="unread-count" class="tabular-nums">0</span>
        </button>

        <button type="button" class="pillBtn pillBtn--ink dash-action-pill" id="btn-logout">Sign out</button>
      </div>
    </div>

    <div class="meta-strip">
      <span class="source-badge mono-label" id="source-badge">LIVE WAREHOUSE</span>
      <span id="last-updated-text" class="tabular-nums">No hardware readings yet</span>
    </div>
  </header>"""


def render_app_nav_rail() -> str:
    """Render the Zone 3 (Authenticated Core Product) persistent sidebar / bottom rail."""
    return """<nav class="nav-rail" aria-label="Dashboard navigation">
      <button type="button" class="nav-item active" data-route="/" data-nav="/">
        <svg class="nav-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6h-5v6H4a1 1 0 0 1-1-1z"/>
        </svg>
        <span data-i18n="nav_home">Home</span>
      </button>
      <button type="button" class="nav-item" data-route="/batches" data-nav="/batches">
        <svg class="nav-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
          <path d="M3.3 7l8.7 5 8.7-5M12 22V12"/>
        </svg>
        <span data-i18n="nav_batches">Batches</span>
      </button>
      <button type="button" class="nav-item" data-route="/alerts" data-nav="/alerts">
        <svg class="nav-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>
          <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
        </svg>
        <span data-i18n="nav_alerts">Alerts</span>
      </button>
      <button type="button" class="nav-item" data-route="/settings" data-nav="/settings">
        <svg class="nav-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="3"/>
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
        </svg>
        <span data-i18n="nav_settings">Settings</span>
      </button>
    </nav>"""


def render_page(html_path: Path, replacements: Dict[str, str]) -> HTMLResponse:
    """Read an HTML shell template and substitute centralized zone layout slots."""
    if not html_path.exists():
        raise HTTPException(status_code=404, detail=f"{html_path.name} not found")
    html = html_path.read_text(encoding="utf-8")
    for token, value in replacements.items():
        html = html.replace(token, value)
    return HTMLResponse(content=html)
