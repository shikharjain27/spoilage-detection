/**
 * Calm Vendor Dashboard Controller (/app.html)
 * Routes: #/ (Home), #/batch/:id, #/batches, #/alerts, #/sim (Simulation Lab - Demo Mode)
 */

import { animateHeaderEnter, animateCardsEnter, animateRankReorder } from "/shared/motion.js";

const state = {
  route: "/",
  selectedBatchId: null,
  batchesTab: "active",
  alertFilter: "all",
  showBatchForm: false,
  editingBatchId: null,
  selectedPhotoIdx: -1,
  soundEnabled: localStorage.getItem("sellfirst_sound") !== "false",
  meta: { mode: "recorded", last_updated: new Date().toISOString() },
  ranking: [],
  soldBatches: [],
  ambient: { temp_c: 27, rh_pct: 68, air_quality: "Normal" },
  alerts: [],
  batchDetail: null,
  charts: [],
  simPlaying: false,
  simSpeed: 10,
  simTimer: null,
  simBanana3d: null,
};

// Map batch stage word/num to design-spec 0..3 stage index
function stageToIndex(stageWord, stageNum) {
  if (stageWord === "Spoiling" || stageNum >= 7) return 3;
  if (stageWord === "Overripe" || stageNum >= 6) return 2;
  if (stageWord === "Ripe" || stageWord === "Yellow" || stageNum >= 3) return 1;
  return 0;
}

function stageDisplayWord(stageWord) {
  if (stageWord === "Waiting for data") return window.t("waiting_for_data");
  const map = {
    Green: "stage_green",
    Yellow: "stage_yellow",
    Ripe: "stage_ripe",
    Overripe: "stage_overripe",
    Spoiling: "stage_spoiling",
  };
  return window.t(map[stageWord] || "stage_green");
}

function statusMeta(status) {
  if (status === "waiting") {
    return {
      icon: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`,
      label: window.t("status_waiting"),
      advice: window.t("advice_waiting"),
    };
  }
  if (status === "sell_today") {
    return {
      icon: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 9v4m0 4h.01M10.3 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/></svg>`,
      label: window.t("status_sell_today"),
      advice: window.t("advice_sell_today"),
    };
  }
  if (status === "sell_soon") {
    return {
      icon: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`,
      label: window.t("status_sell_soon"),
      advice: window.t("advice_sell_soon"),
    };
  }
  return {
    icon: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M20 6L9 17l-5-5"/></svg>`,
    label: window.t("status_fine"),
    advice: window.t("advice_fine"),
  };
}

function translateAir(air) {
  const map = { Normal: "air_normal", Rising: "air_rising", High: "air_high" };
  return window.t(map[air] || "air_normal");
}

function formatTimeAgo(isoString) {
  const diffMs = Date.now() - new Date(isoString).getTime();
  const mins = Math.max(0, Math.floor(diffMs / 60000));
  if (mins < 1) return { text: window.t("updated_just_now"), isOld: false };
  if (mins < 60) return { text: window.t("updated_ago", { time: `${mins}m` }), isOld: false };
  const hours = Math.floor(mins / 60);
  return { text: window.t("updated_ago", { time: `${hours}h` }), isOld: hours >= 3 };
}

function renderSparkline(values) {
  if (!values || values.length < 2) return "";
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const w = 56;
  const h = 22;
  const pts = values
    .map((v, i) => `${((i / (values.length - 1)) * w).toFixed(1)},${(h - ((v - min) / span) * (h - 4) - 2).toFixed(1)}`)
    .join(" ");
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="currentColor" stroke-width="2" points="${pts}"/></svg>`;
}

function destroyCharts() {
  state.charts.forEach((c) => c.destroy());
  state.charts = [];
}

function applyStageTint() {
  let idx = 0;
  if (state.route === "/batch" && state.batchDetail) {
    idx = stageToIndex(state.batchDetail.stage, state.batchDetail.stage_num);
  } else if (state.ranking.length > 0) {
    idx = stageToIndex(state.ranking[0].stage, state.ranking[0].stage_num);
  }
  document.body.dataset.stage = String(idx);
  document.body.style.backgroundColor = "var(--hero)";
}

function updateGlobalChrome() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = window.t(el.getAttribute("data-i18n"));
  });

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-lang") === window.currentLang);
  });

  const isSimRoute = state.route === "/sim";
  const navSim = document.getElementById("nav-sim-item");
  navSim.classList.toggle("hidden", !isSimRoute && state.meta.mode !== "simulation");

  document.querySelectorAll(".nav-item").forEach((btn) => {
    const r = btn.getAttribute("data-route");
    btn.classList.toggle("active", state.route === r || (state.route === "/batch" && r === "/"));
  });

  const badge = document.getElementById("source-badge");
  const simBanner = document.getElementById("sim-banner");
  const modeMap = { recorded: "source_recorded", live: "source_live", simulation: "source_simulation" };
  badge.textContent = window.t(modeMap[state.meta.mode] || "source_recorded");
  simBanner.classList.toggle("hidden", state.meta.mode !== "simulation");

  const updatedEl = document.getElementById("last-updated-text");
  const ago = formatTimeAgo(state.meta.last_updated);
  updatedEl.innerHTML = ago.isOld
    ? `<span class="stale-warning">⚠ ${window.t("data_old_warning")} (${ago.text})</span>`
    : ago.text;

  document.getElementById("unread-count").textContent = state.alerts.length;
  applyStageTint();
}

async function refreshData(animate = false) {
  const [meta, ranking, sold, ambient, alerts] = await Promise.all([
    window.API.getMeta(),
    window.API.getRanking("active"),
    window.API.getRanking("sold"),
    window.API.getAmbient(),
    window.API.getAlerts(),
  ]);

  state.meta = meta;
  state.ranking = ranking;
  state.soldBatches = sold;
  state.ambient = ambient;
  state.alerts = alerts;

  if (!state.selectedBatchId && ranking.length > 0) {
    state.selectedBatchId = ranking[0].batch_id;
  }
  if (state.selectedBatchId) {
    state.batchDetail = await window.API.getBatchDetail(state.selectedBatchId);
  }

  updateGlobalChrome();
  renderView(animate);
}

function renderDataNotesHTML(item) {
  if (!item) return "";
  const notes = [];
  if (item.assessment_completeness && item.assessment_completeness !== "COMPLETE") {
    notes.push(`<span class="data-note">${window.t("incomplete_data_warning")}</span>`);
  }
  if (item.is_stale) {
    notes.push(`<span class="data-note">${window.t("data_old_warning")}</span>`);
  }
  return notes.join("");
}

function formatDaysShort(days) {
  return days === null || days === undefined
    ? window.t("waiting_for_data")
    : window.t("days_left_short", { days });
}

function renderRankedListHTML(list) {
  return list
    .map((b, idx) => {
      const sm = statusMeta(b.status);
      const selectedClass = b.batch_id === state.selectedBatchId ? "selected" : "";
      return `
        <button type="button" class="batch-row ${selectedClass}" data-batch-id="${b.batch_id}">
          <span class="rank-num">${idx + 1}</span>
          <img src="${b.photo_url}" alt="${b.name}" class="thumb-sm">
          <div class="batch-row-info">
            <div class="batch-row-name">${b.name}${renderDataNotesHTML(b)}</div>
            <div class="batch-row-days">${formatDaysShort(b.days_left)}</div>
          </div>
          <span aria-hidden="true">${renderSparkline(b.weight_trend)}</span>
          <span class="status-chip status-${b.status}">${sm.icon} ${sm.label}</span>
        </button>
      `;
    })
    .join("");
}

function renderHeroCardHTML(top) {
  const topMeta = statusMeta(top.status);
  const heroText =
    top.days_left === null || top.days_left === undefined
      ? `${top.name} – ${window.t("waiting_for_data")}`
      : window.t("hero_summary", { name: top.name, days: top.days_left });
  return `
    <section class="dash-card hero-tinted-card" aria-label="Sell First Recommendation">
      <div class="eyebrow">${window.t("sell_first_eyebrow")}</div>
      <div style="display:flex;align-items:center;gap:16px;">
        <img src="${top.photo_url}" alt="${top.name}" class="thumb-lg">
        <div>
          <div class="big-number">${heroText}</div>
          <div style="margin-top:8px;">
            <span class="status-chip status-${top.status}">${topMeta.icon} ${topMeta.label}</span>
            ${renderDataNotesHTML(top)}
          </div>
        </div>
      </div>
      <div class="btn-row">
        <button type="button" class="btnOmbre" id="hero-view-btn" data-id="${top.batch_id}">
          <span class="btnOmbre__face">${window.t("btn_view_batch")}</span>
        </button>
        <button type="button" class="pillBtn" id="hero-sold-btn" data-id="${top.batch_id}">
          ${window.t("btn_mark_sold")}
        </button>
      </div>
    </section>
  `;
}

function renderHome() {
  if (state.ranking.length === 0) {
    return `
      <section class="dash-card">
        <p class="section-title">${window.t("empty_batches")}</p>
        <button type="button" class="btnOmbre" id="home-add-empty">
          <span class="btnOmbre__face">${window.t("btn_add_batch")}</span>
        </button>
      </section>
    `;
  }

  const top = state.ranking[0];
  const latestTwoAlerts = state.alerts.slice(0, 2);
  const alertsHtml = latestTwoAlerts.length
    ? latestTwoAlerts
        .map(
          (a) => `
        <button type="button" class="alert-item" data-alert-batch="${a.batch_id}">
          <span aria-hidden="true">${a.type === "sell_today" ? "🔴" : "⚠️"}</span>
          <span style="flex:1">${a.message}</span>
          <span style="font-size:13px;color:var(--muted)">${a.time_ago || ""}</span>
        </button>
      `
        )
        .join("")
    : `<p style="color:var(--muted)">${window.t("no_alerts")}</p>`;

  const desktopDetailHtml =
    window.innerWidth >= 1024 && state.batchDetail
      ? `<aside>${renderBatchDetail(state.batchDetail, "detail-preview-", true)}</aside>`
      : "";

  return `
    <div class="home-split">
      <div>
        ${renderHeroCardHTML(top)}

        <section class="dash-card">
          <h2 class="section-title">${window.t("your_batches_title")}</h2>
          <div class="batch-list" id="home-batch-list">${renderRankedListHTML(state.ranking)}</div>
        </section>

        <section class="dash-card">
          <h2 class="section-title">${window.t("storage_room_title")}${state.ambient.is_stale ? `<span class="data-note">${window.t("data_old_warning")}</span>` : ""}</h2>
          <div class="room-strip">
            <div class="room-item">
              <div class="room-val">🌡 ${state.ambient.temp_c !== null && state.ambient.temp_c !== undefined ? `${state.ambient.temp_c}°C` : "—"}</div>
              <div class="room-label">${window.t("label_temp")}</div>
            </div>
            <div class="room-item">
              <div class="room-val">💧 ${state.ambient.rh_pct !== null && state.ambient.rh_pct !== undefined ? `${state.ambient.rh_pct}%` : "—"}</div>
              <div class="room-label">${window.t("label_humidity")}</div>
            </div>
            <div class="room-item">
              <div class="room-val">🍃 ${translateAir(state.ambient.air_quality)}</div>
              <div class="room-label">${window.t("label_air")}</div>
            </div>
          </div>
        </section>

        <section class="dash-card">
          <h2 class="section-title">${window.t("latest_alerts_title")}</h2>
          ${alertsHtml}
          <div class="btn-row">
            <button type="button" class="pillBtn" id="home-see-alerts">${window.t("btn_see_all_alerts")}</button>
            <button type="button" class="pillBtn" id="home-add-batch">${window.t("btn_add_batch")}</button>
          </div>
        </section>
      </div>
      ${desktopDetailHtml}
    </div>
  `;
}

function renderBatchDetail(detail, prefix, isInlinePreview = false) {
  if (!detail) return `<section class="dash-card">${window.t("loading_text")}</section>`;
  const sm = statusMeta(detail.status);
  const history = detail.photo_history || [];
  const activePhoto =
    state.selectedPhotoIdx >= 0 && history[state.selectedPhotoIdx]
      ? history[state.selectedPhotoIdx].photo_url
      : detail.photo_url;

  const historyStrip = history
    .map(
      (h, i) => `
    <button type="button" class="photo-thumb-btn ${state.selectedPhotoIdx === i ? "active" : ""}" data-photo-idx="${i}">
      <img src="${h.photo_url}" alt="${h.day || h.stage}" style="width:44px;height:44px;object-fit:cover;border-radius:8px;">
      <span>${h.day || stageDisplayWord(h.stage)}</span>
    </button>
  `
    )
    .join("");

  return `
    <section class="dash-card">
      ${!isInlinePreview ? `<button type="button" class="pillBtn" id="${prefix}btn-back" style="margin-bottom:12px;">${window.t("btn_back")}</button>` : ""}
      ${detail.sensor_fault ? `<div class="stale-warning" style="margin-bottom:10px;">⚠ ${window.t("sensor_fault_msg")}</div>` : ""}

      <img src="${activePhoto}" alt="${detail.name}" class="photo-hero">
      ${
        history.length
          ? `<div style="font-size:13px;font-weight:500;margin-bottom:4px;">${window.t("photo_history_title")}</div><div class="photo-strip">${historyStrip}</div>`
          : ""
      }

      <div class="big-number">${detail.days_left === null || detail.days_left === undefined ? window.t("waiting_for_data") : window.t("days_left_long", { days: detail.days_left })}</div>
      <div style="display:flex;align-items:center;gap:10px;margin:8px 0;flex-wrap:wrap;">
        <span class="status-chip status-${detail.status}">${sm.icon} ${sm.label}</span>
        <strong>${stageDisplayWord(detail.stage)}</strong>
        ${renderDataNotesHTML(detail)}
      </div>
      <p style="margin-bottom:12px;">${sm.advice}</p>

      <div class="btn-row">
        <button type="button" class="btnOmbre" id="${prefix}btn-mark-sold" data-id="${detail.batch_id}">
          <span class="btnOmbre__face">${window.t("btn_mark_sold")}</span>
        </button>
        <button type="button" class="pillBtn" id="${prefix}btn-edit-batch" data-id="${detail.batch_id}">
          ${window.t("btn_edit_batch")}
        </button>
      </div>

      <details style="margin-top:16px;padding:12px;background:var(--cream);border-radius:14px;">
        <summary style="font-weight:500;cursor:pointer;">${window.t("how_we_know_title")}</summary>
        <p style="margin-top:8px;font-size:15px;">${window.t("how_we_know_body")}</p>
      </details>
    </section>

    <section class="dash-card">
      <h3 class="section-title">${window.t("chart_weight_lost")}</h3>
      <p class="chart-caption">${window.t("chart_weight_lost_cap")}</p>
      <div class="chart-box"><canvas id="${prefix}chart-weight"></canvas></div>
    </section>

    <section class="dash-card">
      <h3 class="section-title">${window.t("chart_days_left")}</h3>
      <p class="chart-caption">${window.t("chart_days_left_cap")}</p>
      <div class="chart-box"><canvas id="${prefix}chart-days"></canvas></div>
    </section>

    <section class="dash-card">
      <h3 class="section-title">${window.t("chart_ambient")}</h3>
      <p class="chart-caption">${window.t("chart_ambient_cap")}</p>
      <div class="chart-box"><canvas id="${prefix}chart-ambient"></canvas></div>
    </section>
  `;
}

function initDetailCharts(prefix) {
  if (!window.Chart || !state.batchDetail || !state.batchDetail.charts) return;
  const c = state.batchDetail.charts;
  const makeLine = (canvasId, labels, datasets) => {
    const el = document.getElementById(canvasId);
    if (!el) return;
    state.charts.push(
      new window.Chart(el.getContext("2d"), {
        type: "line",
        data: { labels, datasets },
        options: { responsive: true, maintainAspectRatio: false },
      })
    );
  };

  makeLine(`${prefix}chart-weight`, c.weight_lost.map((p) => p.ts), [
    { label: "%", data: c.weight_lost.map((p) => p.value), borderColor: "#2E7D32", tension: 0.25 },
  ]);
  makeLine(`${prefix}chart-days`, c.days_left.map((p) => p.ts), [
    { label: window.t("nav_batches"), data: c.days_left.map((p) => p.value), borderColor: "#F9A825", tension: 0.25 },
  ]);
  makeLine(`${prefix}chart-ambient`, c.ambient.map((p) => p.ts), [
    { label: "°C", data: c.ambient.map((p) => p.temp_c), borderColor: "#D32F2F", tension: 0.25 },
    { label: "% RH", data: c.ambient.map((p) => p.rh_pct), borderColor: "#5B93BA", tension: 0.25 },
  ]);
}

function renderBatchesManage() {
  const list = state.batchesTab === "active" ? state.ranking : state.soldBatches;
  const editTarget = state.editingBatchId
    ? state.ranking.concat(state.soldBatches).find((b) => b.batch_id === state.editingBatchId)
    : null;

  const formHtml = state.showBatchForm
    ? `
    <section class="dash-card">
      <h2 class="section-title">${editTarget ? window.t("form_edit_title") : window.t("form_add_title")}</h2>
      <form id="batch-manage-form" class="form-grid">
        <div class="form-field">
          <label for="f-name">${window.t("field_name")}</label>
          <input id="f-name" required value="${editTarget ? editTarget.name : ""}" placeholder="Batch 4">
        </div>
        <div class="form-field">
          <label for="f-product">${window.t("field_product")}</label>
          <select id="f-product"><option value="Banana">${window.t("product_banana")}</option></select>
        </div>
        <div class="form-field">
          <label for="f-weight">${window.t("field_weight")}</label>
          <input id="f-weight" type="number" min="100" required value="${editTarget ? editTarget.initial_weight_g : 1000}">
        </div>
        <div class="form-field">
          <label for="f-date">${window.t("field_start_date")}</label>
          <input id="f-date" type="date" value="${editTarget && editTarget.start_date ? editTarget.start_date : new Date().toISOString().slice(0, 10)}">
        </div>
        <div class="form-field">
          <label for="f-tray">${window.t("field_tray")}</label>
          <select id="f-tray">
            <option value="1" ${editTarget && editTarget.tray === 1 ? "selected" : ""}>1</option>
            <option value="2" ${editTarget && editTarget.tray === 2 ? "selected" : ""}>2</option>
            <option value="3" ${editTarget && editTarget.tray === 3 ? "selected" : ""}>3</option>
          </select>
        </div>
        <div class="form-field">
          <label for="f-ripeness">${window.t("field_ripeness")}</label>
          <select id="f-ripeness">
            <option value="Green">${window.t("stage_green")}</option>
            <option value="Yellow">${window.t("stage_yellow")}</option>
            <option value="Ripe">${window.t("stage_ripe")}</option>
          </select>
        </div>
        <div class="btn-row">
          <button type="submit" class="btnOmbre"><span class="btnOmbre__face">${window.t("btn_save")}</span></button>
          <button type="button" class="pillBtn" id="btn-cancel-form">${window.t("btn_cancel")}</button>
        </div>
      </form>
    </section>
  `
    : "";

  const rowsHtml = list.length
    ? list
        .map((b) => {
          const sm = statusMeta(b.status);
          return `
          <div class="dash-card">
            <div style="display:flex;align-items:center;gap:14px;">
              <img src="${b.photo_url}" alt="${b.name}" class="thumb-sm">
              <div style="flex:1">
                <div class="batch-row-name">${b.name}</div>
                ${
                  state.batchesTab === "active"
                    ? `<div class="batch-row-days">${formatDaysShort(b.days_left)} • <span class="status-chip status-${b.status}">${sm.icon} ${sm.label}</span>${renderDataNotesHTML(b)}</div>`
                    : `<div class="batch-row-days">${window.t("sold_on", { date: b.sold_on || "—" })}</div>`
                }
              </div>
            </div>
            <div class="btn-row">
              <button type="button" class="pillBtn btn-edit-item" data-id="${b.batch_id}">${window.t("btn_edit")}</button>
              <button type="button" class="pillBtn btn-del-item" style="color:var(--sell-today)" data-id="${b.batch_id}">${window.t("btn_delete")}</button>
            </div>
          </div>
        `;
        })
        .join("")
    : `<section class="dash-card"><p>${state.batchesTab === "active" ? window.t("empty_batches") : window.t("empty_sold")}</p></section>`;

  return `
    <div class="chip-row" style="justify-content:space-between;align-items:center;">
      <div class="chip-row" style="margin-bottom:0;">
        <button type="button" class="chip ${state.batchesTab === "active" ? "active" : ""}" data-tab="active">${window.t("tab_active")}</button>
        <button type="button" class="chip ${state.batchesTab === "sold" ? "active" : ""}" data-tab="sold">${window.t("tab_sold")}</button>
      </div>
      <button type="button" class="btnOmbre" id="btn-open-add"><span class="btnOmbre__face">${window.t("btn_add_batch")}</span></button>
    </div>
    ${formHtml}
    ${rowsHtml}
  `;
}

function renderAlertsPage() {
  const filtered = state.alerts.filter((a) => {
    if (state.alertFilter === "sell_today") return a.type === "sell_today";
    if (state.alertFilter === "data_problem") return a.type === "data_problem";
    return true;
  });

  const groups = {};
  filtered.forEach((a) => {
    const g = a.day_group || "Today";
    if (!groups[g]) groups[g] = [];
    groups[g].push(a);
  });

  const groupsHtml = Object.keys(groups).length
    ? Object.entries(groups)
        .map(
          ([day, items]) => `
        <h3 style="margin:12px 0 8px;font-size:15px;color:var(--muted);">${day}</h3>
        ${items
          .map((a) => {
            const b = state.ranking.find((x) => x.batch_id === a.batch_id);
            const photo = b ? b.photo_url : "/static/assets/banana_stage_4.svg";
            return `
            <button type="button" class="alert-item" data-alert-batch="${a.batch_id}">
              <span aria-hidden="true">${a.type === "sell_today" ? "🔴" : "⚠️"}</span>
              <img src="${photo}" alt="${a.batch_id}" class="thumb-sm">
              <span style="flex:1">${a.message}</span>
              <span style="font-size:13px;color:var(--muted);">${a.time_ago || ""}</span>
            </button>
          `;
          })
          .join("")}
      `
        )
        .join("")
    : `<p>${window.t("no_alerts")}</p>`;

  return `
    <section class="dash-card">
      <h2 class="section-title">${window.t("settings_title")}</h2>
      <label style="display:flex;align-items:center;gap:10px;min-height:48px;cursor:pointer;">
        <input type="checkbox" id="toggle-sound" ${state.soundEnabled ? "checked" : ""} style="width:20px;height:20px;">
        <span>${window.t("toggle_sound")}</span>
      </label>
    </section>

    <div class="chip-row">
      <button type="button" class="chip ${state.alertFilter === "all" ? "active" : ""}" data-filter="all">${window.t("filter_all")}</button>
      <button type="button" class="chip ${state.alertFilter === "sell_today" ? "active" : ""}" data-filter="sell_today">${window.t("filter_sell_today")}</button>
      <button type="button" class="chip ${state.alertFilter === "data_problem" ? "active" : ""}" data-filter="data_problem">${window.t("filter_data_problems")}</button>
    </div>

    <section class="dash-card">${groupsHtml}</section>
  `;
}

function renderSimulationLab() {
  const sim = window.MOCK_STORE.sim;
  const top = state.ranking[0];

  return `
    <div class="sim-grid">
      <section class="dash-card">
        <h1 class="section-title">${window.t("sim_title")}</h1>
        <p style="color:var(--muted);margin-bottom:16px;">${window.t("sim_subtitle")}</p>

        <div class="btn-row" style="margin-bottom:16px;">
          <button type="button" class="btnOmbre" id="sim-play-btn">
            <span class="btnOmbre__face">${state.simPlaying ? window.t("sim_pause") : window.t("sim_play")}</span>
          </button>
          <div class="chip-row" style="margin-bottom:0;">
            <button type="button" class="chip ${state.simSpeed === 1 ? "active" : ""}" data-speed="1">1x</button>
            <button type="button" class="chip ${state.simSpeed === 10 ? "active" : ""}" data-speed="10">10x</button>
            <button type="button" class="chip ${state.simSpeed === 100 ? "active" : ""}" data-speed="100">100x</button>
          </div>
        </div>

        <div class="form-field" style="margin-bottom:14px;">
          <label for="sim-day-slider">${window.t("sim_day_scrubber")}: <strong id="sim-day-label">${window.t("sim_day_val", { day: sim.day })}</strong></label>
          <input type="range" id="sim-day-slider" min="0" max="10" step="0.5" value="${sim.day}">
        </div>

        <div class="home-split" style="margin-bottom:14px;">
          <div class="form-field">
            <label for="sim-temp-slider">${window.t("label_temp")}: <strong id="sim-temp-label">${sim.temp_c}°C</strong></label>
            <input type="range" id="sim-temp-slider" min="15" max="40" step="1" value="${sim.temp_c}">
          </div>
          <div class="form-field">
            <label for="sim-rh-slider">${window.t("label_humidity")}: <strong id="sim-rh-label">${sim.rh_pct}%</strong></label>
            <input type="range" id="sim-rh-slider" min="30" max="95" step="1" value="${sim.rh_pct}">
          </div>
        </div>

        <div style="border-top:1px solid var(--card-border);padding-top:12px;">
          <div class="btn-row" style="align-items:flex-end;margin-top:0;">
            <div class="form-field" style="flex:1;min-width:140px;">
              <label for="sim-ref-select">${window.t("sim_ref_sample")}</label>
              <select id="sim-ref-select">
                <option value="Ref-Cavendish">Cavendish (Fast)</option>
                <option value="Ref-Robusta">Robusta (Medium)</option>
                <option value="Ref-GrandNaine">Grand Naine (Firm)</option>
              </select>
            </div>
            <div class="form-field" style="width:130px;">
              <label for="sim-offset-input">${window.t("sim_start_offset")}</label>
              <input id="sim-offset-input" type="number" min="0" max="8" value="1">
            </div>
            <button type="button" class="pillBtn" id="sim-add-virtual-btn">${window.t("sim_btn_add")}</button>
          </div>
        </div>

        <div class="btn-row" style="margin-top:16px;">
          <button type="button" class="pillBtn" id="sim-reset-btn">${window.t("sim_btn_reset")}</button>
          <button type="button" class="pillBtn" id="sim-switch-recorded-btn">${window.t("sim_btn_recorded")}</button>
        </div>
      </section>

      <!-- Desktop Only: 3D Banana Hand bound to selected batch's simulated stage -->
      <section class="dash-card sim-3d-card">
        <canvas id="sim-banana-canvas" width="320" height="320"></canvas>
        <div style="font-size:14px;color:var(--muted);margin-top:8px;">
          ${top ? `${top.name}: ${stageDisplayWord(top.stage)}` : ""}
        </div>
      </section>
    </div>

    <div id="sim-mirror">
      ${top ? renderHeroCardHTML(top) : ""}
      <section class="dash-card">
        <h2 class="section-title">${window.t("your_batches_title")}</h2>
        <div class="batch-list" id="sim-batch-list">${renderRankedListHTML(state.ranking)}</div>
      </section>
    </div>
  `;
}

// --- Render & Bind Dispatcher ---
function renderView(animate = false) {
  destroyCharts();
  const container = document.getElementById("main-content");

  if (state.route === "/") {
    container.innerHTML = renderHome();
    bindHomeEvents();
    if (window.innerWidth >= 1024 && state.batchDetail) initDetailCharts("detail-preview-");
  } else if (state.route === "/batch") {
    container.innerHTML = renderBatchDetail(state.batchDetail, "");
    bindDetailEvents("");
    initDetailCharts("");
  } else if (state.route === "/batches") {
    container.innerHTML = renderBatchesManage();
    bindBatchesEvents();
  } else if (state.route === "/alerts") {
    container.innerHTML = renderAlertsPage();
    bindAlertsEvents();
  } else if (state.route === "/sim") {
    container.innerHTML = renderSimulationLab();
    bindSimEvents();
  }

  if (animate) animateCardsEnter(container);
}

// --- Event Bindings ---
function bindHomeEvents() {
  document.querySelectorAll("#home-batch-list .batch-row").forEach((row) => {
    row.addEventListener("click", async () => {
      const id = row.getAttribute("data-batch-id");
      state.selectedBatchId = id;
      state.selectedPhotoIdx = -1;
      state.batchDetail = await window.API.getBatchDetail(id);
      if (window.innerWidth < 1024) navigate(`/batch/${id}`);
      else renderView(false);
    });
  });

  const viewBtn = document.getElementById("hero-view-btn");
  if (viewBtn) viewBtn.addEventListener("click", () => navigate(`/batch/${viewBtn.getAttribute("data-id")}`));

  const soldBtn = document.getElementById("hero-sold-btn");
  if (soldBtn) {
    soldBtn.addEventListener("click", async () => {
      await window.API.markSold(soldBtn.getAttribute("data-id"));
      state.selectedBatchId = null;
      await refreshData(true);
    });
  }

  const seeAlerts = document.getElementById("home-see-alerts");
  if (seeAlerts) seeAlerts.addEventListener("click", () => navigate("/alerts"));

  const addBtn = document.getElementById("home-add-batch") || document.getElementById("home-add-empty");
  if (addBtn) {
    addBtn.addEventListener("click", () => {
      state.showBatchForm = true;
      state.editingBatchId = null;
      navigate("/batches");
    });
  }

  document.querySelectorAll("[data-alert-batch]").forEach((el) => {
    el.addEventListener("click", () => navigate(`/batch/${el.getAttribute("data-alert-batch")}`));
  });

  if (window.innerWidth >= 1024) bindDetailEvents("detail-preview-");
}

function bindDetailEvents(prefix) {
  const backBtn = document.getElementById(`${prefix}btn-back`);
  if (backBtn) backBtn.addEventListener("click", () => navigate("/"));

  const soldBtn = document.getElementById(`${prefix}btn-mark-sold`);
  if (soldBtn) {
    soldBtn.addEventListener("click", async () => {
      await window.API.markSold(soldBtn.getAttribute("data-id"));
      state.selectedBatchId = null;
      navigate("/");
    });
  }

  const editBtn = document.getElementById(`${prefix}btn-edit-batch`);
  if (editBtn) {
    editBtn.addEventListener("click", () => {
      state.editingBatchId = editBtn.getAttribute("data-id");
      state.showBatchForm = true;
      navigate("/batches");
    });
  }

  document.querySelectorAll(".photo-thumb-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedPhotoIdx = Number(btn.getAttribute("data-photo-idx"));
      renderView(false);
    });
  });
}

function bindBatchesEvents() {
  document.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.batchesTab = btn.getAttribute("data-tab");
      renderView(true);
    });
  });

  const openAdd = document.getElementById("btn-open-add");
  if (openAdd) {
    openAdd.addEventListener("click", () => {
      state.editingBatchId = null;
      state.showBatchForm = true;
      renderView(false);
    });
  }

  const cancelBtn = document.getElementById("btn-cancel-form");
  if (cancelBtn) {
    cancelBtn.addEventListener("click", () => {
      state.showBatchForm = false;
      state.editingBatchId = null;
      renderView(false);
    });
  }

  const form = document.getElementById("batch-manage-form");
  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      await window.API.createBatch({
        batch_id: state.editingBatchId || undefined,
        name: document.getElementById("f-name").value,
        product: document.getElementById("f-product").value,
        initial_weight_g: document.getElementById("f-weight").value,
        start_date: document.getElementById("f-date").value,
        tray: document.getElementById("f-tray").value,
        ripeness: document.getElementById("f-ripeness").value,
      });
      state.showBatchForm = false;
      state.editingBatchId = null;
      await refreshData(true);
    });
  }

  document.querySelectorAll(".btn-edit-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.editingBatchId = btn.getAttribute("data-id");
      state.showBatchForm = true;
      renderView(false);
    });
  });

  document.querySelectorAll(".btn-del-item").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (window.confirm(window.t("confirm_delete"))) {
        await window.API.deleteBatch(btn.getAttribute("data-id"));
        await refreshData(true);
      }
    });
  });
}

function bindAlertsEvents() {
  const soundToggle = document.getElementById("toggle-sound");
  if (soundToggle) {
    soundToggle.addEventListener("change", () => {
      state.soundEnabled = soundToggle.checked;
      localStorage.setItem("sellfirst_sound", String(state.soundEnabled));
    });
  }

  document.querySelectorAll("[data-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.alertFilter = btn.getAttribute("data-filter");
      renderView(true);
    });
  });

  document.querySelectorAll("[data-alert-batch]").forEach((el) => {
    el.addEventListener("click", () => navigate(`/batch/${el.getAttribute("data-alert-batch")}`));
  });
}

async function initSimBanana3D() {
  if (window.innerWidth < 1024) return;
  const canvas = document.getElementById("sim-banana-canvas");
  if (!canvas) return;
  try {
    const { createBananaScene } = await import("/shared/banana3d.js");
    state.simBanana3d = createBananaScene(canvas, { width: 320 });
    state.simBanana3d.resize(300);
    const top = state.ranking[0];
    const r = top ? stageToIndex(top.stage, top.stage_num) : 0;
    state.simBanana3d.setRipeness(r);
    state.simBanana3d.render();
  } catch (e) {
    console.warn("3D preview unavailable:", e);
  }
}

async function updateSimResultsInPlace() {
  state.ranking = await window.API.getRanking("active");
  state.ambient = await window.API.getAmbient();
  state.meta = await window.API.getMeta();
  updateGlobalChrome();

  const mirrorEl = document.getElementById("sim-mirror");
  const listEl = document.getElementById("sim-batch-list");
  if (mirrorEl && listEl) {
    animateRankReorder(listEl, () => {
      const top = state.ranking[0];
      mirrorEl.innerHTML = `
        ${top ? renderHeroCardHTML(top) : ""}
        <section class="dash-card">
          <h2 class="section-title">${window.t("your_batches_title")}</h2>
          <div class="batch-list" id="sim-batch-list">${renderRankedListHTML(state.ranking)}</div>
        </section>
      `;
    });
  }

  if (state.simBanana3d && state.ranking[0]) {
    const r = stageToIndex(state.ranking[0].stage, state.ranking[0].stage_num);
    state.simBanana3d.setRipeness(r);
    state.simBanana3d.render();
  }
}

function bindSimEvents() {
  initSimBanana3D();

  const applyUpdate = async () => {
    const day = Number(document.getElementById("sim-day-slider").value);
    const temp_c = Number(document.getElementById("sim-temp-slider").value);
    const rh_pct = Number(document.getElementById("sim-rh-slider").value);
    document.getElementById("sim-day-label").textContent = window.t("sim_day_val", { day });
    document.getElementById("sim-temp-label").textContent = `${temp_c}°C`;
    document.getElementById("sim-rh-label").textContent = `${rh_pct}%`;

    await window.API.simControl({ play: state.simPlaying, speed: state.simSpeed, day, temp_c, rh_pct });
    await updateSimResultsInPlace();
  };

  document.getElementById("sim-day-slider").addEventListener("input", applyUpdate);
  document.getElementById("sim-temp-slider").addEventListener("input", applyUpdate);
  document.getElementById("sim-rh-slider").addEventListener("input", applyUpdate);

  document.getElementById("sim-play-btn").addEventListener("click", () => {
    state.simPlaying = !state.simPlaying;
    clearInterval(state.simTimer);
    if (state.simPlaying) {
      const ms = state.simSpeed === 100 ? 400 : state.simSpeed === 10 ? 900 : 2000;
      state.simTimer = setInterval(() => {
        const slider = document.getElementById("sim-day-slider");
        if (!slider) return;
        let next = Number(slider.value) + 0.5;
        if (next > 10) next = 0;
        slider.value = String(next);
        applyUpdate();
      }, ms);
    }
    document.querySelector("#sim-play-btn .btnOmbre__face").textContent = state.simPlaying
      ? window.t("sim_pause")
      : window.t("sim_play");
  });

  document.querySelectorAll("[data-speed]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.simSpeed = Number(btn.getAttribute("data-speed"));
      document.querySelectorAll("[data-speed]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });

  document.getElementById("sim-add-virtual-btn").addEventListener("click", async () => {
    const refId = document.getElementById("sim-ref-select").value;
    const offset = Number(document.getElementById("sim-offset-input").value || 0);
    await window.API.simAddVirtualBatch(refId, offset);
    await updateSimResultsInPlace();
  });

  document.getElementById("sim-reset-btn").addEventListener("click", async () => {
    state.simPlaying = false;
    clearInterval(state.simTimer);
    document.getElementById("sim-day-slider").value = "0";
    document.getElementById("sim-temp-slider").value = "27";
    document.getElementById("sim-rh-slider").value = "68";
    await applyUpdate();
  });

  document.getElementById("sim-switch-recorded-btn").addEventListener("click", async () => {
    state.simPlaying = false;
    clearInterval(state.simTimer);
    await window.API.switchMode("recorded");
    navigate("/");
  });
}

// --- Hash Router ---
async function handleHashRoute() {
  const raw = window.location.hash.replace(/^#/, "") || "/";
  if (raw.startsWith("/batch/")) {
    const id = raw.split("/batch/")[1];
    state.route = "/batch";
    state.selectedBatchId = id;
    state.selectedPhotoIdx = -1;
    state.batchDetail = await window.API.getBatchDetail(id);
  } else if (raw === "/batches" || raw === "/alerts" || raw === "/sim") {
    state.route = raw;
  } else {
    state.route = "/";
  }
  updateGlobalChrome();
  renderView(true);
}

function navigate(path) {
  window.location.hash = `#${path}`;
}

window.addEventListener("hashchange", handleHashRoute);

document.addEventListener("DOMContentLoaded", async () => {
  animateHeaderEnter(document.getElementById("dash-header"));

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      window.setLanguage(btn.getAttribute("data-lang"));
      updateGlobalChrome();
      renderView(false);
    });
  });

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => navigate(btn.getAttribute("data-route")));
  });

  document.getElementById("btn-bell").addEventListener("click", () => navigate("/alerts"));

  await refreshData(false);
  await handleHashRoute();
  setInterval(() => refreshData(false), 30000);
});
