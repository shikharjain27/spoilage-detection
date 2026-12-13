/**
 * Section B Controller (/demo/sim)
 * Talks strictly to /api/demo/sim/* backed by isolated data/sim_replay.db.
 * Includes choreographed GSAP entrance & FLIP rank-reorder springs matching /.
 */

const state = {
  snap: null,
  selectedBatchId: null,
  selectedAlertId: null,
  playing: false,
  speed: 10,
  timer: null,
  chart: null,
  stepping: false,
  entered: false,
};

const REDUCED_MOTION = () =>
  window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const STAGE_WORDS = ["FRESH", "RIPE", "OVERRIPE", "SPOILING"];

function stageBucket(stageNum) {
  if (stageNum === null || stageNum === undefined) return "0";
  if (stageNum >= 6.2) return "3";
  if (stageNum >= 5.2) return "2";
  if (stageNum >= 2.6) return "1";
  return "0";
}

function statusMeta(status) {
  if (status === "sell_today") return { label: "Sell today", icon: "▲" };
  if (status === "sell_soon") return { label: "Sell soon", icon: "●" };
  if (status === "fine") return { label: "Fine", icon: "✓" };
  return { label: "Waiting", icon: "○" };
}

function sparklineSvg(vals) {
  if (!vals || vals.length < 2) return "";
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  const span = max - min || 1;
  const w = 52;
  const h = 20;
  const coords = vals.map((v, i) => [
    Number(((i / (vals.length - 1)) * w).toFixed(1)),
    Number((h - ((v - min) / span) * (h - 6) - 3).toFixed(1)),
  ]);
  const pts = coords.map(([x, y]) => `${x},${y}`).join(" ");
  const [lx, ly] = coords[coords.length - 1];
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/><circle cx="${lx}" cy="${ly}" r="2" fill="currentColor"/></svg>`;
}

function animateEntrance() {
  if (state.entered || REDUCED_MOTION() || !window.gsap) return;
  state.entered = true;

  const header = document.getElementById("site-header");
  if (header) {
    window.gsap.fromTo(
      header,
      { yPercent: -110, autoAlpha: 0 },
      { yPercent: 0, autoAlpha: 1, duration: 0.7, ease: "power3.out", clearProps: "transform,opacity,visibility" }
    );
  }

  const els = document.querySelectorAll(".sim-enter");
  if (els.length) {
    window.gsap.fromTo(
      els,
      { y: 22, autoAlpha: 0 },
      {
        y: 0,
        autoAlpha: 1,
        duration: 0.65,
        ease: "power3.out",
        stagger: 0.06,
        delay: 0.08,
        clearProps: "transform,opacity,visibility",
      }
    );
  }
}

function animateRankReorder(listEl, renderFn) {
  if (!listEl || REDUCED_MOTION() || !window.gsap) {
    renderFn();
    return;
  }
  const prevTops = new Map();
  listEl.querySelectorAll("[data-batch-id]").forEach((el) => {
    prevTops.set(el.getAttribute("data-batch-id"), el.getBoundingClientRect().top);
  });

  renderFn();

  listEl.querySelectorAll("[data-batch-id]").forEach((el) => {
    const id = el.getAttribute("data-batch-id");
    const oldTop = prevTops.get(id);
    if (oldTop === undefined) return;
    const dy = oldTop - el.getBoundingClientRect().top;
    if (Math.abs(dy) > 2) {
      window.gsap.fromTo(
        el,
        { y: dy },
        { y: 0, duration: 0.7, ease: "elastic.out(0.85, 0.6)", clearProps: "transform" }
      );
    }
  });
}

function showError(msg) {
  const el = document.getElementById("sim-error");
  if (!msg) {
    el.classList.add("hidden");
    el.textContent = "";
  } else {
    el.classList.remove("hidden");
    el.textContent = msg;
  }
}

function setPlayButtonLabel(text) {
  const face = document.getElementById("btn-sim-play-face");
  if (face) face.textContent = text;
  else {
    const btn = document.getElementById("btn-sim-play");
    if (btn) btn.textContent = text;
  }
}

function stopPlayback() {
  state.playing = false;
  if (state.timer) {
    clearInterval(state.timer);
    state.timer = null;
  }
  setPlayButtonLabel("Play");
}

function startPlayback() {
  stopPlayback();
  state.playing = true;
  setPlayButtonLabel("Pause");
  const delayMs = state.speed >= 60 ? 350 : state.speed >= 10 ? 750 : 1600;
  state.timer = setInterval(async () => {
    if (state.stepping) return;
    const rs = state.snap && state.snap.run_state;
    if (rs && rs.current_tick_idx >= rs.total_ticks - 1) {
      stopPlayback();
      return;
    }
    state.stepping = true;
    try {
      const res = await fetch("/api/demo/sim/step", { method: "POST" });
      if (res.ok) renderSnapshot(await res.json());
    } finally {
      state.stepping = false;
    }
  }, delayMs);
}

function compactDirective(text) {
  if (!text) return "—";
  const dashIdx = text.indexOf("—");
  if (dashIdx > 0) return text.slice(0, dashIdx).trim();
  return text.length > 52 ? `${text.slice(0, 49)}…` : text;
}

function renderSnapshot(snap) {
  state.snap = snap;
  if (!snap || !snap.initialized) return;

  const rs = snap.run_state;
  const batches = snap.batches || [];
  const ambient = snap.ambient || {};
  const alerts = snap.alerts || [];

  state.speed = rs.speed_multiplier || 10;
  document.querySelectorAll("[data-speed]").forEach((btn) => {
    btn.classList.toggle("is-active", Number(btn.getAttribute("data-speed")) === state.speed);
  });

  // Scrubber & clock tag
  const maxTick = Math.max(0, (rs.total_ticks || 1) - 1);
  const scrubber = document.getElementById("sim-scrubber");
  scrubber.max = String(maxTick);
  scrubber.value = String(Math.max(0, rs.current_tick_idx));
  document.getElementById("sim-scrub-label").textContent = `DAY ${Number(rs.elapsed_days || 0).toFixed(1)}`;
  document.getElementById("sim-clock-tag").textContent = `DAY ${Number(rs.elapsed_days || 0).toFixed(1)} · TICK ${rs.current_tick_idx}/${maxTick}`;

  // Climate offset labels & SMTP settings
  document.getElementById("sim-temp-off").value = rs.temp_offset_c || 0;
  document.getElementById("lbl-temp-off").textContent = `${rs.temp_offset_c >= 0 ? "+" : ""}${Number(rs.temp_offset_c || 0).toFixed(1)}°C`;

  document.getElementById("sim-smtp-toggle").checked = Boolean(rs.live_smtp_enabled);
  if (document.activeElement !== document.getElementById("sim-smtp-email")) {
    document.getElementById("sim-smtp-email").value = rs.demo_recipient_email || "vendor@demo.local";
  }
  document.getElementById("sim-smtp-cap").textContent = `LIVE SMTP: ${rs.live_smtp_sent_count || 0} / ${rs.live_smtp_max || 2}`;

  // Hero card (#1 urgent batch) & stage backdrop sync
  const top = batches[0];
  if (top) {
    const bucket = stageBucket(top.ripeness_stage_num);
    document.body.dataset.stage = bucket;
    const ghostEl = document.getElementById("sim-ghost-word");
    if (ghostEl) ghostEl.textContent = STAGE_WORDS[Number(bucket)] || "FRESH";

    const sm = statusMeta(top.status);
    document.getElementById("sim-hero-photo").innerHTML = `<img src="${top.photo_url}" alt="${top.name}">`;
    const chip = document.getElementById("sim-hero-chip");
    chip.className = `status-chip status-${top.status}`;
    chip.textContent = `${sm.icon} ${sm.label}`;
    document.getElementById("sim-hero-name").textContent = `${top.batch_id} · ${top.name}`;
    document.getElementById("sim-hero-days").textContent =
      top.days_left !== null ? `${top.days_left.toFixed(1)} days left` : "Waiting";

    const actionEl = document.getElementById("sim-hero-action");
    actionEl.textContent = compactDirective(top.recommendation_text);
    actionEl.title = top.recommendation_text || "Recommended clearance action";
    document.getElementById("hero-sim-driver").textContent = top.primary_driver || "—";
  }

  // Ranked list with FLIP rank-reorder spring
  if (!state.selectedBatchId && top) state.selectedBatchId = top.batch_id;
  const listEl = document.getElementById("sim-batch-list");
  animateRankReorder(listEl, () => {
    listEl.innerHTML = batches
      .map((b, idx) => {
        const sm = statusMeta(b.status);
        const selected = b.batch_id === state.selectedBatchId ? "is-selected" : "";
        const barPct = b.days_left !== null ? Math.max(12, Math.min(100, Math.round((1 - b.days_left / 7.0) * 100))) : 10;
        return `
          <button type="button" class="batch-row ${selected}" data-batch="${b.batch_id}" data-batch-id="${b.batch_id}" title="${b.primary_driver || b.name}">
            <span class="batch-row-rank">#${idx + 1}</span>
            <img src="${b.photo_url}" alt="${b.name}" class="batch-row-thumb">
            <div>
              <div class="batch-row-name">${b.name}</div>
              <div class="batch-row-sub">${b.stage} · ${b.current_weight_g.toFixed(0)} g (−${b.weight_loss_pct.toFixed(1)}%)</div>
            </div>
            <span class="batch-row-spark">${sparklineSvg(b.weight_trend)}</span>
            <div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px;">
              <span class="batch-row-days">${b.days_left !== null ? `${b.days_left.toFixed(1)}d` : "—"}</span>
              <span class="status-chip status-${b.status}">${sm.icon} ${sm.label}</span>
            </div>
            <span class="row-bar is-${b.status}" style="width:${barPct}%;"></span>
          </button>
        `;
      })
      .join("");
  });

  listEl.querySelectorAll("[data-batch]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedBatchId = btn.getAttribute("data-batch");
      renderSnapshot(state.snap);
    });
  });

  // Room KPIs
  document.getElementById("sim-temp-val").textContent = ambient.temp_c !== null ? `${ambient.temp_c}°C` : "—";
  document.getElementById("sim-pressure-val").textContent = ambient.pressure_hpa !== null && ambient.pressure_hpa !== undefined
    ? `${ambient.pressure_hpa} hPa`
    : "—";
  document.getElementById("sim-air-val").textContent = ambient.air_quality || "Normal";
  document.getElementById("sim-air-badge").textContent = `AIR: ${String(ambient.air_quality || "Normal").toUpperCase()}`;
  document.getElementById("sim-gas-sub").textContent = ambient.gas_res_ohm
    ? `${(ambient.gas_res_ohm / 1000).toFixed(1)} kΩ`
    : "— kΩ";

  // Selected batch progression
  const selected = batches.find((b) => b.batch_id === state.selectedBatchId) || top;
  if (selected) renderSelectedDetail(selected);

  // Alert inbox
  renderAlertInbox(alerts);
}

function renderSelectedDetail(batch) {
  document.getElementById("sim-detail-title").textContent = `${batch.batch_id} · ${batch.name}`;
  document.getElementById("sim-detail-meta").textContent = batch.ripeness_stage_num
    ? `STAGE ${batch.ripeness_stage_num.toFixed(1)} / 7.0`
    : "—";

  const strip = document.getElementById("sim-photo-strip");
  const photos = (batch.history && batch.history.photos) || [];
  strip.innerHTML = photos
    .map(
      (p) => `
      <div class="photo-chip">
        <img src="${p.photo_url}" alt="${p.stage_word} tick ${p.tick}">
        <span class="tabular">T${p.tick} · ${p.stage_word}</span>
      </div>
    `
    )
    .join("");

  const canvas = document.getElementById("sim-curve-chart");
  if (!canvas || typeof Chart === "undefined") return;
  const ctx = canvas.getContext("2d");
  const daysSeries = (batch.history && batch.history.days_left) || [];
  const lossSeries = (batch.history && batch.history.weight_loss) || [];
  const labels = daysSeries.map((d) => `T${d.tick}`);

  if (state.chart) {
    state.chart.data.labels = labels;
    state.chart.data.datasets[0].data = daysSeries.map((d) => d.value);
    state.chart.data.datasets[1].data = lossSeries.map((l) => l.value);
    state.chart.update("none");
    return;
  }

  const gradDays = ctx.createLinearGradient(0, 0, 0, 180);
  gradDays.addColorStop(0, "rgba(63, 125, 50, 0.16)");
  gradDays.addColorStop(1, "rgba(63, 125, 50, 0)");

  state.chart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Days Left",
          data: daysSeries.map((d) => d.value),
          yAxisID: "y",
          borderColor: "#3F7D32",
          backgroundColor: gradDays,
          borderWidth: 2,
          fill: true,
          tension: 0.3,
          pointRadius: 0,
          pointHoverRadius: 4,
        },
        {
          label: "Weight Loss (%)",
          data: lossSeries.map((l) => l.value),
          yAxisID: "y1",
          borderColor: "#D4572B",
          backgroundColor: "transparent",
          borderWidth: 1.75,
          borderDash: [4, 3],
          tension: 0.3,
          pointRadius: 0,
          pointHoverRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { boxWidth: 10, font: { size: 11, family: "Inter Tight" } } },
        tooltip: {
          backgroundColor: "#1E2A3A",
          titleFont: { family: "JetBrains Mono", size: 11 },
          bodyFont: { family: "Inter Tight", size: 12 },
          padding: 10,
          cornerRadius: 10,
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { maxTicksLimit: 7, font: { size: 10, family: "JetBrains Mono" }, color: "#556274" },
        },
        y: {
          type: "linear",
          position: "left",
          beginAtZero: true,
          suggestedMax: 6,
          grid: { color: "rgba(30, 42, 58, 0.06)" },
          ticks: { maxTicksLimit: 5, font: { size: 10, family: "JetBrains Mono" }, color: "#3F7D32", callback: (v) => `${v}d` },
        },
        y1: {
          type: "linear",
          position: "right",
          beginAtZero: true,
          suggestedMax: 8,
          grid: { drawOnChartArea: false },
          ticks: { maxTicksLimit: 5, font: { size: 10, family: "JetBrains Mono" }, color: "#D4572B", callback: (v) => `${v}%` },
        },
      },
    },
  });
}

function renderAlertInbox(alerts) {
  document.getElementById("sim-alert-count").textContent = `${alerts.length} ALERTS`;
  const listEl = document.getElementById("sim-alert-list");
  const iframe = document.getElementById("sim-email-iframe");

  if (!alerts.length) {
    listEl.innerHTML = `<div class="empty-box">No threshold crossings yet. Press <strong>Play</strong> or scrub ahead to trigger alerts.</div>`;
    iframe.srcdoc = `<body style="font-family:'Inter Tight',sans-serif;color:#556274;padding:24px;background:#F7FAFF;margin:0;">Select or trigger a simulation alert to preview the email template.</body>`;
    return;
  }

  if (!state.selectedAlertId || !alerts.some((a) => a.id === state.selectedAlertId)) {
    state.selectedAlertId = alerts[0].id;
  }

  listEl.innerHTML = alerts
    .map((a) => {
      const sel = a.id === state.selectedAlertId ? "is-selected" : "";
      const chipCls = a.urgency_level === "CRITICAL" ? "sell_today" : "sell_soon";
      return `
        <button type="button" class="alert-row ${sel}" data-alert-id="${a.id}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <span class="status-chip status-${chipCls}">${a.urgency_level} · ${a.batch_id}</span>
            <span class="mono-tag" style="color:var(--muted);">${a.delivery_status}</span>
          </div>
          <div style="font-weight:600;font-size:13px;">${a.subject}</div>
          <div class="card-sub tabular">Tick ${a.tick_idx} · To ${a.recipient}</div>
        </button>
      `;
    })
    .join("");

  listEl.querySelectorAll("[data-alert-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedAlertId = Number(btn.getAttribute("data-alert-id"));
      renderAlertInbox(alerts);
    });
  });

  const active = alerts.find((a) => a.id === state.selectedAlertId) || alerts[0];
  if (active) {
    iframe.srcdoc = active.html_body || `<pre>${active.plain_text}</pre>`;
  }
}

async function loadRunsDropdown() {
  const sel = document.getElementById("sim-run-select");
  try {
    const res = await fetch("/api/demo/sim/runs");
    if (!res.ok) return;
    const runs = await res.json();
    sel.innerHTML = runs
      .map((r) => `<option value="${r.run_id}">${r.title} (${r.duration_days}d)</option>`)
      .join("");
  } catch (_) {}
}

function bindEvents() {
  document.getElementById("btn-sim-play").addEventListener("click", () => {
    if (state.playing) stopPlayback();
    else startPlayback();
  });

  document.getElementById("btn-sim-step").addEventListener("click", async () => {
    stopPlayback();
    const res = await fetch("/api/demo/sim/step", { method: "POST" });
    if (res.ok) renderSnapshot(await res.json());
  });

  document.getElementById("btn-sim-reset").addEventListener("click", async () => {
    stopPlayback();
    state.selectedBatchId = null;
    state.selectedAlertId = null;
    const res = await fetch("/api/demo/sim/reset", { method: "POST" });
    if (res.ok) renderSnapshot(await res.json());
  });

  document.querySelectorAll("[data-speed]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      state.speed = Number(btn.getAttribute("data-speed"));
      await fetch("/api/demo/sim/control", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ speed_multiplier: state.speed }),
      });
      if (state.playing) startPlayback();
      else {
        document.querySelectorAll("[data-speed]").forEach((b) => {
          b.classList.toggle("is-active", Number(b.getAttribute("data-speed")) === state.speed);
        });
      }
    });
  });

  document.getElementById("sim-scrubber").addEventListener("change", async (e) => {
    stopPlayback();
    const tick = Number(e.target.value);
    const res = await fetch("/api/demo/sim/scrub", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tick_idx: tick }),
    });
    if (res.ok) renderSnapshot(await res.json());
  });

  const applyClimate = async () => {
    const temp_offset_c = Number(document.getElementById("sim-temp-off").value);
    const res = await fetch("/api/demo/sim/control", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ temp_offset_c }),
    });
    if (res.ok) renderSnapshot(await res.json());
  };
  document.getElementById("sim-temp-off").addEventListener("change", applyClimate);

  document.getElementById("btn-save-smtp").addEventListener("click", async () => {
    const live_smtp_enabled = document.getElementById("sim-smtp-toggle").checked;
    const demo_recipient_email = document.getElementById("sim-smtp-email").value.trim() || "vendor@demo.local";
    const res = await fetch("/api/demo/sim/alert-settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ live_smtp_enabled, demo_recipient_email }),
    });
    if (res.ok) renderSnapshot(await res.json());
  });

  document.getElementById("sim-run-select").addEventListener("change", async (e) => {
    stopPlayback();
    state.selectedBatchId = null;
    const res = await fetch("/api/demo/sim/load", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run_id: e.target.value }),
    });
    if (res.ok) renderSnapshot(await res.json());
  });
}

async function init() {
  bindEvents();
  animateEntrance();
  await loadRunsDropdown();
  try {
    const res = await fetch("/api/demo/sim/state");
    if (res.ok) {
      const snap = await res.json();
      renderSnapshot(snap);
      if (snap.run_state) {
        document.getElementById("sim-run-select").value = snap.run_state.run_id;
      }
    }
  } catch (err) {
    showError("Unable to reach Section B replay backend.");
  }
}

init();
