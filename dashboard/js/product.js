/**
 * Vendor-Facing Product App Controller (Pages 1–4: Home, Batch Detail, Batches, Alerts)
 * Completely independent from the Demo/Simulation Lab (/demo).
 */

(function () {
  const state = {
    route: "home",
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
  };

  // --- Helpers ---
  function statusMeta(status) {
    if (status === "sell_today") return { icon: "🔴", label: window.t("status_sell_today"), advice: window.t("advice_sell_today") };
    if (status === "sell_soon") return { icon: "🟡", label: window.t("status_sell_soon"), advice: window.t("advice_sell_soon") };
    return { icon: "🟢", label: window.t("status_fine"), advice: window.t("advice_fine") };
  }

  function translateStage(stage) {
    const map = {
      Green: "stage_green",
      Yellow: "stage_yellow",
      Ripe: "stage_ripe",
      Overripe: "stage_overripe",
      Spoiling: "stage_spoiling",
    };
    return window.t(map[stage] || "stage_green");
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
      .map((v, i) => {
        const x = (i / (values.length - 1)) * w;
        const y = h - ((v - min) / span) * (h - 4) - 2;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="currentColor" stroke-width="2" points="${pts}"/></svg>`;
  }

  function destroyCharts() {
    state.charts.forEach((c) => c.destroy());
    state.charts = [];
  }

  // --- Global UI Updates ---
  function updateGlobalChrome() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = window.t(el.getAttribute("data-i18n"));
    });

    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-lang") === window.currentLang);
    });

    document.querySelectorAll(".nav-item").forEach((btn) => {
      const r = btn.getAttribute("data-route");
      btn.classList.toggle("active", state.route === r || (state.route === "batch" && r === "home"));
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

    const unreadEl = document.getElementById("unread-count");
    unreadEl.textContent = state.alerts.length;
  }

  // --- Data Refresh ---
  async function refreshData() {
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
    renderView();
  }

  // --- View Renderers ---
  function renderView() {
    destroyCharts();
    const container = document.getElementById("main-content");
    if (state.route === "home") {
      container.innerHTML = renderHome();
      bindHomeEvents();
      if (window.innerWidth >= 1024 && state.batchDetail) {
        initDetailCharts("detail-preview-");
      }
    } else if (state.route === "batch") {
      container.innerHTML = renderBatchDetail(state.batchDetail, "");
      bindDetailEvents("");
      initDetailCharts("");
    } else if (state.route === "batches") {
      container.innerHTML = renderBatchesManage();
      bindBatchesEvents();
    } else if (state.route === "alerts") {
      container.innerHTML = renderAlertsPage();
      bindAlertsEvents();
    }
  }

  function renderHome() {
    if (state.ranking.length === 0) {
      return `
        <section class="card">
          <p class="section-title">${window.t("empty_batches")}</p>
          <button type="button" class="btn btn-primary" id="home-add-empty">${window.t("btn_add_batch")}</button>
        </section>
      `;
    }

    const top = state.ranking[0];
    const topMeta = statusMeta(top.status);
    const latestTwoAlerts = state.alerts.slice(0, 2);

    const listHtml = state.ranking
      .map((b, idx) => {
        const sm = statusMeta(b.status);
        const selectedClass = b.batch_id === state.selectedBatchId ? "selected" : "";
        return `
          <button type="button" class="batch-row ${selectedClass}" data-batch-id="${b.batch_id}">
            <span class="rank-num">${idx + 1}</span>
            <img src="${b.photo_url}" alt="${b.name}" class="thumb-sm">
            <div class="batch-row-info">
              <div class="batch-row-name">${b.name}</div>
              <div class="batch-row-days">${window.t("days_left_short", { days: b.days_left })}</div>
            </div>
            <span aria-hidden="true">${renderSparkline(b.weight_trend)}</span>
            <span class="status-chip status-${b.status}">${sm.icon} ${sm.label}</span>
          </button>
        `;
      })
      .join("");

    const alertsHtml = latestTwoAlerts.length
      ? latestTwoAlerts
          .map(
            (a) => `
          <button type="button" class="alert-item" data-alert-batch="${a.batch_id}">
            <span aria-hidden="true">${a.type === "sell_today" ? "🔴" : "⚠️"}</span>
            <span style="flex:1">${a.message}</span>
            <span style="font-size:13px; color:var(--text-muted)">${a.time_ago || ""}</span>
          </button>
        `
          )
          .join("")
      : `<p style="color:var(--text-muted)">${window.t("no_alerts")}</p>`;

    const desktopDetailHtml =
      window.innerWidth >= 1024 && state.batchDetail
        ? `<aside class="desktop-detail-pane">${renderBatchDetail(state.batchDetail, "detail-preview-", true)}</aside>`
        : "";

    return `
      <div class="home-split">
        <div>
          <!-- Answer-First Hero Card -->
          <section class="card" aria-label="Sell First Recommendation">
            <div class="eyebrow">${window.t("sell_first_eyebrow")}</div>
            <div class="hero-row">
              <img src="${top.photo_url}" alt="${top.name}" class="thumb-lg">
              <div>
                <div class="big-number">${window.t("hero_summary", { name: top.name, days: top.days_left })}</div>
                <div style="margin-top:6px;">
                  <span class="status-chip status-${top.status}">${topMeta.icon} ${topMeta.label}</span>
                </div>
              </div>
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn-primary" id="hero-view-btn" data-id="${top.batch_id}">${window.t("btn_view_batch")}</button>
              <button type="button" class="btn" id="hero-sold-btn" data-id="${top.batch_id}">${window.t("btn_mark_sold")}</button>
            </div>
          </section>

          <!-- Ranked Batches List -->
          <section class="card">
            <h2 class="section-title">${window.t("your_batches_title")}</h2>
            <div class="batch-list">${listHtml}</div>
          </section>

          <!-- Shared Storage Room Conditions -->
          <section class="card">
            <h2 class="section-title">${window.t("storage_room_title")}</h2>
            <div class="room-strip">
              <div class="room-item">
                <div class="room-val">🌡 ${state.ambient.temp_c}°C</div>
                <div class="room-label">${window.t("label_temp")}</div>
              </div>
              <div class="room-item">
                <div class="room-val">💧 ${state.ambient.rh_pct}%</div>
                <div class="room-label">${window.t("label_humidity")}</div>
              </div>
              <div class="room-item">
                <div class="room-val">🍃 ${translateAir(state.ambient.air_quality)}</div>
                <div class="room-label">${window.t("label_air")}</div>
              </div>
            </div>
          </section>

          <!-- Latest Alerts -->
          <section class="card">
            <h2 class="section-title">${window.t("latest_alerts_title")}</h2>
            ${alertsHtml}
            <button type="button" class="btn" id="home-see-alerts" style="width:100%; margin-top:8px;">
              ${window.t("btn_see_all_alerts")}
            </button>
          </section>

          <button type="button" class="btn btn-primary fab-add" id="home-add-batch">${window.t("btn_add_batch")}</button>
        </div>
        ${desktopDetailHtml}
      </div>
    `;
  }

  function renderBatchDetail(detail, prefix, isInlinePreview = false) {
    if (!detail) return `<section class="card">${window.t("loading_text")}</section>`;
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
        <img src="${h.photo_url}" alt="${h.day || h.stage}" style="width:44px;height:44px;object-fit:cover;border-radius:6px;">
        <span>${h.day || translateStage(h.stage)}</span>
      </button>
    `
      )
      .join("");

    return `
      <section class="card">
        ${!isInlinePreview ? `<button type="button" class="btn" id="${prefix}btn-back" style="margin-bottom:12px;">${window.t("btn_back")}</button>` : ""}
        ${detail.sensor_fault ? `<div class="stale-warning" style="margin-bottom:10px;">⚠ ${window.t("sensor_fault_msg")}</div>` : ""}

        <img src="${activePhoto}" alt="${detail.name}" class="photo-hero">
        ${
          history.length
            ? `<div style="font-size:13px;font-weight:600;margin-bottom:4px;">${window.t("photo_history_title")}</div><div class="photo-strip">${historyStrip}</div>`
            : ""
        }

        <div class="big-number">${window.t("days_left_long", { days: detail.days_left })}</div>
        <div style="display:flex;align-items:center;gap:10px;margin:8px 0;">
          <span class="status-chip status-${detail.status}">${sm.icon} ${sm.label}</span>
          <strong>${translateStage(detail.stage)}</strong>
        </div>
        <p style="margin-bottom:12px;">${sm.advice}</p>

        <div class="btn-row">
          <button type="button" class="btn btn-primary" id="${prefix}btn-mark-sold" data-id="${detail.batch_id}">${window.t("btn_mark_sold")}</button>
          <button type="button" class="btn" id="${prefix}btn-edit-batch" data-id="${detail.batch_id}">${window.t("btn_edit_batch")}</button>
        </div>

        <details style="margin-top:16px;padding:12px;background:var(--bg);border-radius:12px;">
          <summary style="font-weight:700;cursor:pointer;">${window.t("how_we_know_title")}</summary>
          <p style="margin-top:8px;font-size:15px;">${window.t("how_we_know_body")}</p>
        </details>
      </section>

      <section class="card">
        <h3 class="section-title">${window.t("chart_weight_lost")}</h3>
        <p class="chart-caption">${window.t("chart_weight_lost_cap")}</p>
        <div class="chart-box"><canvas id="${prefix}chart-weight"></canvas></div>
      </section>

      <section class="card">
        <h3 class="section-title">${window.t("chart_days_left")}</h3>
        <p class="chart-caption">${window.t("chart_days_left_cap")}</p>
        <div class="chart-box"><canvas id="${prefix}chart-days"></canvas></div>
      </section>

      <section class="card">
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

    makeLine(
      `${prefix}chart-weight`,
      c.weight_lost.map((p) => p.ts),
      [{ label: "%", data: c.weight_lost.map((p) => p.value), borderColor: "#2E7D32", tension: 0.25 }]
    );

    makeLine(
      `${prefix}chart-days`,
      c.days_left.map((p) => p.ts),
      [{ label: window.t("nav_batches"), data: c.days_left.map((p) => p.value), borderColor: "#F9A825", tension: 0.25 }]
    );

    makeLine(
      `${prefix}chart-ambient`,
      c.ambient.map((p) => p.ts),
      [
        { label: "°C", data: c.ambient.map((p) => p.temp_c), borderColor: "#D32F2F", tension: 0.25 },
        { label: "% RH", data: c.ambient.map((p) => p.rh_pct), borderColor: "#5F6368", tension: 0.25 },
      ]
    );
  }

  function renderBatchesManage() {
    const list = state.batchesTab === "active" ? state.ranking : state.soldBatches;
    const editTarget = state.editingBatchId
      ? state.ranking.concat(state.soldBatches).find((b) => b.batch_id === state.editingBatchId)
      : null;

    const formHtml = state.showBatchForm
      ? `
      <section class="card">
        <h2 class="section-title">${editTarget ? window.t("form_edit_title") : window.t("form_add_title")}</h2>
        <form id="batch-manage-form" class="form-grid">
          <div class="form-field">
            <label for="f-name">${window.t("field_name")}</label>
            <input id="f-name" required value="${editTarget ? editTarget.name : ""}" placeholder="Batch 4">
          </div>
          <div class="form-field">
            <label for="f-product">${window.t("field_product")}</label>
            <select id="f-product">
              <option value="Banana">${window.t("product_banana")}</option>
            </select>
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
            <button type="submit" class="btn btn-primary">${window.t("btn_save")}</button>
            <button type="button" class="btn" id="btn-cancel-form">${window.t("btn_cancel")}</button>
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
            <div class="card">
              <div class="hero-row">
                <img src="${b.photo_url}" alt="${b.name}" class="thumb-sm">
                <div style="flex:1">
                  <div class="batch-row-name">${b.name}</div>
                  ${
                    state.batchesTab === "active"
                      ? `<div class="batch-row-days">${window.t("days_left_short", { days: b.days_left })} • <span class="status-chip status-${b.status}">${sm.icon} ${sm.label}</span></div>`
                      : `<div class="batch-row-days">${window.t("sold_on", { date: b.sold_on || "—" })}</div>`
                  }
                </div>
              </div>
              <div class="btn-row">
                <button type="button" class="btn btn-edit-item" data-id="${b.batch_id}">${window.t("btn_edit")}</button>
                <button type="button" class="btn btn-danger btn-del-item" data-id="${b.batch_id}">${window.t("btn_delete")}</button>
              </div>
            </div>
          `;
          })
          .join("")
      : `<section class="card"><p>${state.batchesTab === "active" ? window.t("empty_batches") : window.t("empty_sold")}</p></section>`;

    return `
      <div class="chip-row" style="justify-content:space-between;align-items:center;">
        <div class="chip-row" style="margin-bottom:0;">
          <button type="button" class="chip ${state.batchesTab === "active" ? "active" : ""}" data-tab="active">${window.t("tab_active")}</button>
          <button type="button" class="chip ${state.batchesTab === "sold" ? "active" : ""}" data-tab="sold">${window.t("tab_sold")}</button>
        </div>
        <button type="button" class="btn btn-primary" id="btn-open-add">${window.t("btn_add_batch")}</button>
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
          <h3 style="margin:12px 0 8px;font-size:15px;color:var(--text-muted);">${day}</h3>
          ${items
            .map((a) => {
              const b = state.ranking.find((x) => x.batch_id === a.batch_id);
              const photo = b ? b.photo_url : "/static/assets/banana_stage_4.svg";
              return `
              <button type="button" class="alert-item" data-alert-batch="${a.batch_id}">
                <span aria-hidden="true">${a.type === "sell_today" ? "🔴" : "⚠️"}</span>
                <img src="${photo}" alt="${a.batch_id}" class="thumb-sm">
                <span style="flex:1">${a.message}</span>
                <span style="font-size:13px;color:var(--text-muted);">${a.time_ago || ""}</span>
              </button>
            `;
            })
            .join("")}
        `
          )
          .join("")
      : `<p>${window.t("no_alerts")}</p>`;

    return `
      <section class="card">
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

      <section class="card">${groupsHtml}</section>
    `;
  }

  // --- Event Binding ---
  function bindHomeEvents() {
    document.querySelectorAll(".batch-row").forEach((row) => {
      row.addEventListener("click", async () => {
        const id = row.getAttribute("data-batch-id");
        state.selectedBatchId = id;
        state.selectedPhotoIdx = -1;
        state.batchDetail = await window.API.getBatchDetail(id);
        if (window.innerWidth < 1024) {
          navigate("batch", id);
        } else {
          renderView();
        }
      });
    });

    const viewBtn = document.getElementById("hero-view-btn");
    if (viewBtn) viewBtn.addEventListener("click", () => navigate("batch", viewBtn.getAttribute("data-id")));

    const soldBtn = document.getElementById("hero-sold-btn");
    if (soldBtn) {
      soldBtn.addEventListener("click", async () => {
        await window.API.markSold(soldBtn.getAttribute("data-id"));
        state.selectedBatchId = null;
        await refreshData();
      });
    }

    const seeAlerts = document.getElementById("home-see-alerts");
    if (seeAlerts) seeAlerts.addEventListener("click", () => navigate("alerts"));

    const addBtn = document.getElementById("home-add-batch") || document.getElementById("home-add-empty");
    if (addBtn) {
      addBtn.addEventListener("click", () => {
        state.showBatchForm = true;
        state.editingBatchId = null;
        navigate("batches");
      });
    }

    document.querySelectorAll("[data-alert-batch]").forEach((el) => {
      el.addEventListener("click", () => navigate("batch", el.getAttribute("data-alert-batch")));
    });

    if (window.innerWidth >= 1024) bindDetailEvents("detail-preview-");
  }

  function bindDetailEvents(prefix) {
    const backBtn = document.getElementById(`${prefix}btn-back`);
    if (backBtn) backBtn.addEventListener("click", () => navigate("home"));

    const soldBtn = document.getElementById(`${prefix}btn-mark-sold`);
    if (soldBtn) {
      soldBtn.addEventListener("click", async () => {
        await window.API.markSold(soldBtn.getAttribute("data-id"));
        state.selectedBatchId = null;
        navigate("home");
      });
    }

    const editBtn = document.getElementById(`${prefix}btn-edit-batch`);
    if (editBtn) {
      editBtn.addEventListener("click", () => {
        state.editingBatchId = editBtn.getAttribute("data-id");
        state.showBatchForm = true;
        navigate("batches");
      });
    }

    document.querySelectorAll(".photo-thumb-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedPhotoIdx = Number(btn.getAttribute("data-photo-idx"));
        renderView();
      });
    });
  }

  function bindBatchesEvents() {
    document.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.batchesTab = btn.getAttribute("data-tab");
        renderView();
      });
    });

    const openAdd = document.getElementById("btn-open-add");
    if (openAdd) {
      openAdd.addEventListener("click", () => {
        state.editingBatchId = null;
        state.showBatchForm = true;
        renderView();
      });
    }

    const cancelBtn = document.getElementById("btn-cancel-form");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => {
        state.showBatchForm = false;
        state.editingBatchId = null;
        renderView();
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
        await refreshData();
      });
    }

    document.querySelectorAll(".btn-edit-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.editingBatchId = btn.getAttribute("data-id");
        state.showBatchForm = true;
        renderView();
      });
    });

    document.querySelectorAll(".btn-del-item").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (window.confirm(window.t("confirm_delete"))) {
          await window.API.deleteBatch(btn.getAttribute("data-id"));
          await refreshData();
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
        renderView();
      });
    });

    document.querySelectorAll("[data-alert-batch]").forEach((el) => {
      el.addEventListener("click", () => navigate("batch", el.getAttribute("data-alert-batch")));
    });
  }

  async function navigate(route, batchId = null) {
    state.route = route;
    if (batchId) {
      state.selectedBatchId = batchId;
      state.selectedPhotoIdx = -1;
      state.batchDetail = await window.API.getBatchDetail(batchId);
    }
    window.location.hash = batchId ? `#${route}/${batchId}` : `#${route}`;
    updateGlobalChrome();
    renderView();
  }

  // --- Init ---
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        window.setLanguage(btn.getAttribute("data-lang"));
        updateGlobalChrome();
        renderView();
      });
    });

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => navigate(btn.getAttribute("data-route")));
    });

    document.getElementById("btn-bell").addEventListener("click", () => navigate("alerts"));

    refreshData();
    setInterval(refreshData, 30000);
  });
})();
