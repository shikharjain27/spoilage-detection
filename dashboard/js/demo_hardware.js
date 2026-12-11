/**
 * Section A Controller (/demo/hardware)
 * Talks strictly to /api/demo/hardware/* and /ws/demo/hardware (pure in-memory session).
 */

const state = {
  snapshot: null,
  autoTimer: null,
  chart: null,
  compareChart: null,
  ws: null,
};

function stageBucket(stageNum) {
  if (stageNum === null || stageNum === undefined) return "0";
  if (stageNum >= 6.2) return "3";
  if (stageNum >= 5.2) return "2";
  if (stageNum >= 2.6) return "1";
  return "0";
}

function rslToStatus(days) {
  if (days === null || days === undefined) return { cls: "waiting", label: "Waiting", icon: "○" };
  if (days <= 2.0) return { cls: "sell_today", label: "Sell today", icon: "▲" };
  if (days <= 4.0) return { cls: "sell_soon", label: "Sell soon", icon: "●" };
  return { cls: "fine", label: "Fine", icon: "✓" };
}

function showError(msg) {
  const el = document.getElementById("hw-error");
  if (!msg) {
    el.classList.add("hidden");
    el.textContent = "";
  } else {
    el.classList.remove("hidden");
    el.textContent = msg;
  }
}

function renderSnapshot(snap) {
  state.snapshot = snap;
  if (!snap) return;

  const pred = snap.latest_prediction;
  const vision = snap.latest_vision;
  const reading = snap.latest_reading;
  const serial = snap.serial_status || {};

  // Theme tint from evaluated ripeness
  document.body.dataset.stage = stageBucket(vision ? vision.ripeness_stage : 1.0);

  // Source & Serial link pills
  document.getElementById("hw-source-tag").textContent = `SOURCE: ${String(snap.source_mode || "idle").toUpperCase()}`;
  const linkPill = document.getElementById("serial-link-pill");
  const linkText = document.getElementById("serial-link-text");
  if (serial.connected) {
    linkPill.classList.add("is-live");
    linkText.textContent = `USB Live · ${serial.port || "/dev/ttyUSB0"}`;
  } else {
    linkPill.classList.remove("is-live");
    linkText.textContent = "USB Disconnected · Virtual Ready";
  }

  document.getElementById("hw-updated-at").textContent = snap.last_updated
    ? `Updated ${new Date(snap.last_updated).toLocaleTimeString()}`
    : "Waiting for input";
  document.getElementById("hw-buffer-count").textContent = `${snap.readings_count || 0}/50`;

  // Verdict card
  const days = pred ? pred.predicted_rsl_days : null;
  const statusInfo = rslToStatus(days);
  const chip = document.getElementById("hw-status-chip");
  chip.className = `status-chip status-${statusInfo.cls}`;
  chip.textContent = `${statusInfo.icon} ${statusInfo.label}`;

  document.getElementById("hw-stage-label").textContent = vision
    ? `STAGE ${vision.ripeness_stage.toFixed(1)} / 7.0`
    : "STAGE —";
  document.getElementById("hw-days-left").textContent =
    days !== null && days !== undefined ? `${days.toFixed(1)} days left` : "Waiting";
  document.getElementById("hw-action-text").textContent = pred
    ? pred.recommendation_text
    : "Attach hardware or use Manual Input.";

  // Photo box
  const photoBox = document.getElementById("hw-photo-box");
  if (snap.has_image && snap.image_url) {
    photoBox.innerHTML = `<img src="${snap.image_url}" alt="Live banana frame">`;
  } else {
    photoBox.innerHTML = `<span>Waiting for camera</span>`;
  }

  // Pure Vision metrics (Card 1)
  const cb = (vision && vision.color_breakdown) || {};
  const hasColors = typeof cb.green_ratio === "number" || typeof cb.yellow_ratio === "number";
  const gVal = Number(cb.green_ratio || 0);
  const yVal = Number(cb.yellow_ratio || 0);
  const bVal = Number(cb.brown_ratio || 0);
  const sVal = vision ? Number(vision.brown_spot_ratio || 0) : 0;

  document.getElementById("hw-vis-class").textContent = vision
    ? (vision.top_class ? vision.top_class.replace(/_/g, " ") : "HSV")
    : "NO FRAME";
  const visDays = vision && vision.vision_only_rsl_days !== null && vision.vision_only_rsl_days !== undefined
    ? Number(vision.vision_only_rsl_days)
    : null;
  document.getElementById("hw-vis-only-days").textContent = visDays !== null ? `${visDays.toFixed(1)}d` : "—";

  if (vision && hasColors) {
    const sum = gVal + yVal + bVal || 1;
    document.getElementById("pb-green").style.width = `${Math.round((gVal / sum) * 100)}%`;
    document.getElementById("pb-yellow").style.width = `${Math.round((yVal / sum) * 100)}%`;
    document.getElementById("pb-brown").style.width = `${Math.max(0, 100 - Math.round((gVal / sum) * 100) - Math.round((yVal / sum) * 100))}%`;
    document.getElementById("lbl-green").textContent = `${Math.round(gVal * 100)}%`;
    document.getElementById("lbl-yellow").textContent = `${Math.round(yVal * 100)}%`;
    document.getElementById("lbl-brown").textContent = `${Math.round(bVal * 100)}%`;
    document.getElementById("lbl-spots").textContent = `${Math.round(sVal * 100)}%`;
  } else {
    document.getElementById("pb-green").style.width = "34%";
    document.getElementById("pb-yellow").style.width = "33%";
    document.getElementById("pb-brown").style.width = "33%";
    ["lbl-green", "lbl-yellow", "lbl-brown", "lbl-spots"].forEach((id) => {
      document.getElementById(id).textContent = "—";
    });
  }

  // Technical details + Card 1 meta
  const modelText = vision ? (vision.model_version || "—") : "RF 7-Stage";
  const confText = vision ? `${Math.round((vision.confidence || 0) * 100)}% conf` : "—";
  document.getElementById("hw-vis-model").textContent = modelText;
  document.getElementById("hw-vis-conf").textContent = confText;
  document.getElementById("hw-tech-driver").textContent = pred ? pred.primary_driver : "—";
  document.getElementById("hw-tech-model").textContent = vision ? (vision.model_version || "—") : "—";
  document.getElementById("hw-tech-conf").textContent = vision ? `${Math.round((vision.confidence || 0) * 100)}%` : "—";
  document.getElementById("hw-tech-gas-base").textContent = pred && pred.baseline_ohm
    ? `${(pred.baseline_ohm / 1000).toFixed(1)} kΩ (${pred.baseline_source})`
    : "—";

  // Environmental & Weight factors (Card 2)
  const env = snap.environment_only;
  const setFactorBadge = (elId, val, fallbackReady) => {
    const el = document.getElementById(elId);
    if (!el) return;
    el.classList.remove("is-warn", "is-high");
    if (val !== null && val !== undefined) {
      el.textContent = `${Number(val).toFixed(2)}×`;
      if (val >= 1.6) el.classList.add("is-high");
      else if (val >= 1.2) el.classList.add("is-warn");
    } else if (fallbackReady) {
      el.textContent = "1.00×";
    } else {
      el.textContent = "—×";
    }
  };

  setFactorBadge("hw-factor-weight", env ? env.transpiration_factor : null, Boolean(reading));
  setFactorBadge("hw-factor-temp", env ? env.temperature_factor : null, false);
  setFactorBadge("hw-factor-voc", env ? env.voc_factor : null, false);

  const envMult = env && env.total_decay_multiplier !== null && env.total_decay_multiplier !== undefined
    ? Number(env.total_decay_multiplier)
    : null;
  const envDays = env && env.env_baseline_rsl_days !== null && env.env_baseline_rsl_days !== undefined
    ? Number(env.env_baseline_rsl_days)
    : null;

  const multBadge = document.getElementById("hw-env-mult");
  if (multBadge) {
    multBadge.classList.remove("is-warn", "is-high");
    multBadge.textContent = envMult !== null ? `${envMult.toFixed(2)}×` : "—";
    if (envMult !== null) {
      if (envMult >= 1.6) multBadge.classList.add("is-high");
      else if (envMult >= 1.2) multBadge.classList.add("is-warn");
    }
  }
  document.getElementById("hw-env-days").textContent = envDays !== null ? `${envDays.toFixed(1)}d` : "—";

  // Combined Fusion Crux Trio (Card 3)
  document.getElementById("hw-completeness-tag").textContent = pred
    ? pred.assessment_completeness
    : "IDLE";
  document.getElementById("hw-eq-vision").textContent = visDays !== null ? `${visDays.toFixed(1)}d` : "—";
  document.getElementById("hw-eq-env").textContent = envDays !== null ? `${envDays.toFixed(1)}d` : "—";
  document.getElementById("hw-eq-fused").textContent =
    days !== null && days !== undefined ? `${days.toFixed(1)}d` : "—";

  // KPIs
  document.getElementById("kpi-weight").textContent = reading ? `${reading.weight_g.toFixed(0)} g` : "—";
  document.getElementById("kpi-weight-base").textContent = snap.initial_weight_g
    ? `Start ${snap.initial_weight_g.toFixed(0)} g`
    : "Start —";
  document.getElementById("kpi-temp").textContent = reading ? `${reading.temp_c.toFixed(1)}°C` : "—";
  document.getElementById("kpi-pressure").textContent = reading && reading.pressure_hpa !== null && reading.pressure_hpa !== undefined
    ? `${Number(reading.pressure_hpa).toFixed(0)} hPa`
    : "—";
  document.getElementById("kpi-air").textContent = pred ? (pred.air_quality || "Normal") : "—";
  document.getElementById("kpi-gas-ohm").textContent = reading
    ? `${(reading.gas_res_ohm / 1000).toFixed(1)} kΩ`
    : "— kΩ";

  updateCompareChart(visDays, envDays, days, statusInfo.cls);
  updateChart(snap.readings || []);
}

function updateCompareChart(visDays, envDays, fusedDays, statusCls) {
  const ctx = document.getElementById("hw-compare-chart");
  if (!ctx || typeof Chart === "undefined") return;

  const data = [visDays ?? 0, envDays ?? 0, fusedDays ?? 0];
  const fusedCol =
    statusCls === "sell_today" ? "#D32F2F" : statusCls === "sell_soon" ? "#D4572B" : "#2F6B2A";
  const colors = ["rgba(30, 42, 58, 0.18)", "rgba(30, 42, 58, 0.28)", fusedCol];

  if (state.compareChart) {
    state.compareChart.data.datasets[0].data = data;
    state.compareChart.data.datasets[0].backgroundColor = colors;
    state.compareChart.update("none");
    return;
  }

  state.compareChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: ["Vision", "Env", "Fused"],
      datasets: [
        {
          data,
          backgroundColor: colors,
          borderRadius: 6,
          barThickness: 16,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) => `${Number(c.raw || 0).toFixed(1)} days`,
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
          suggestedMax: 7,
          grid: { color: "rgba(30, 42, 58, 0.06)" },
          ticks: { font: { size: 10 }, callback: (v) => `${v}d` },
        },
        y: {
          grid: { display: false },
          ticks: { font: { size: 11, weight: "500" } },
        },
      },
    },
  });
}

function updateChart(readings) {
  const ctx = document.getElementById("hw-trend-chart");
  if (!ctx || typeof Chart === "undefined") return;

  const labels = readings.map((r) => new Date(r.ts).toLocaleTimeString([], { minute: "2-digit", second: "2-digit" }));
  const temps = readings.map((r) => r.temp_c);
  const gasKohms = readings.map((r) => Number((r.gas_res_ohm / 1000).toFixed(1)));

  if (state.chart) {
    state.chart.data.labels = labels;
    state.chart.data.datasets[0].data = temps;
    state.chart.data.datasets[1].data = gasKohms;
    state.chart.update("none");
    return;
  }

  state.chart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Temp (°C)",
          data: temps,
          yAxisID: "y",
          borderColor: "#D4572B",
          backgroundColor: "rgba(212, 87, 43, 0.1)",
          tension: 0.3,
          pointRadius: 2,
        },
        {
          label: "MQ-135 (kΩ)",
          data: gasKohms,
          yAxisID: "y1",
          borderColor: "#3E63DD",
          backgroundColor: "rgba(62, 99, 221, 0.08)",
          tension: 0.3,
          pointRadius: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { boxWidth: 10, font: { size: 11 } } } },
      scales: {
        x: { ticks: { maxTicksLimit: 6, font: { size: 10 } } },
        y: { position: "left", ticks: { font: { size: 10 } } },
        y1: { position: "right", grid: { drawOnChartArea: false }, ticks: { font: { size: 10 } } },
      },
    },
  });
}

function makePresetBananaBlob(presetKey) {
  const colors = {
    green: "#4E8E3E",
    yellow: "#D6C545",
    ripe: "#F5C62F",
    overripe: "#7B5138",
  };
  const canvas = document.createElement("canvas");
  canvas.width = 320;
  canvas.height = 240;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#F4F6F9";
  ctx.fillRect(0, 0, 320, 240);
  ctx.fillStyle = colors[presetKey] || colors.ripe;
  ctx.beginPath();
  ctx.ellipse(160, 125, 95, 42, -0.15, 0, Math.PI * 2);
  ctx.fill();
  if (presetKey === "overripe" || presetKey === "ripe") {
    ctx.fillStyle = "#4E342E";
    const count = presetKey === "overripe" ? 24 : 5;
    for (let i = 0; i < count; i++) {
      ctx.beginPath();
      ctx.arc(95 + (i * 19) % 130, 105 + (i * 13) % 40, 3, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
}

async function sendVirtualSnapshot(presetBlob = null) {
  showError(null);
  const weight_g = Number(document.getElementById("v-weight").value);
  const temp_c = Number(document.getElementById("v-temp").value);
  const pressure_hpa = Number(document.getElementById("v-pressure").value);
  const gas_res_ohm = Number(document.getElementById("v-gas").value);

  try {
    const res = await fetch("/api/demo/hardware/telemetry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ temp_c, pressure_hpa, gas_res_ohm, weight_g, source_mode: "virtual_ui" }),
    });
    if (!res.ok) throw new Error(`Telemetry HTTP ${res.status}`);
    let snap = await res.json();

    const fileInput = document.getElementById("v-photo-input");
    const fileToSend = presetBlob || (fileInput.files && fileInput.files[0]);
    if (fileToSend) {
      const fd = new FormData();
      fd.append("image", fileToSend, fileToSend.name || "virtual_banana.jpg");
      const imgRes = await fetch("/api/demo/hardware/image?source_mode=virtual_ui", {
        method: "POST",
        body: fd,
      });
      if (!imgRes.ok) throw new Error(`Image HTTP ${imgRes.status}`);
      snap = await imgRes.json();
    }
    renderSnapshot(snap);
  } catch (err) {
    showError(`Failed to send hardware test input: ${err.message}`);
  }
}

function setDrawerOpen(open) {
  const drawer = document.getElementById("virtual-drawer");
  const backdrop = document.getElementById("drawer-backdrop");
  if (!drawer) return;
  drawer.classList.toggle("hidden", !open);
  if (backdrop) backdrop.classList.toggle("hidden", !open);
}

function bindEvents() {
  document.getElementById("btn-toggle-drawer").addEventListener("click", () => {
    const drawer = document.getElementById("virtual-drawer");
    setDrawerOpen(drawer ? drawer.classList.contains("hidden") : true);
  });
  document.getElementById("btn-close-drawer")?.addEventListener("click", () => setDrawerOpen(false));
  document.getElementById("drawer-backdrop")?.addEventListener("click", () => setDrawerOpen(false));
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") setDrawerOpen(false);
  });

  document.getElementById("btn-reset-hw").addEventListener("click", async () => {
    if (state.autoTimer) {
      clearInterval(state.autoTimer);
      state.autoTimer = null;
      document.getElementById("btn-toggle-auto").textContent = "Auto 1 Hz: Off";
    }
    const res = await fetch("/api/demo/hardware/reset", { method: "POST" });
    if (res.ok) renderSnapshot(await res.json());
  });

  const syncLabels = () => {
    document.getElementById("v-weight-val").textContent = `${document.getElementById("v-weight").value} g`;
    document.getElementById("v-temp-val").textContent = `${Number(document.getElementById("v-temp").value).toFixed(1)} °C`;
    document.getElementById("v-pressure-val").textContent = `${Number(document.getElementById("v-pressure").value).toFixed(0)} hPa`;
    document.getElementById("v-gas-val").textContent = `${(Number(document.getElementById("v-gas").value) / 1000).toFixed(1)} kΩ`;
  };
  ["v-weight", "v-temp", "v-pressure", "v-gas"].forEach((id) => {
    document.getElementById(id).addEventListener("input", syncLabels);
  });

  document.getElementById("btn-send-virtual").addEventListener("click", () => sendVirtualSnapshot());

  document.getElementById("btn-toggle-auto").addEventListener("click", () => {
    const btn = document.getElementById("btn-toggle-auto");
    if (state.autoTimer) {
      clearInterval(state.autoTimer);
      state.autoTimer = null;
      btn.textContent = "Auto 1 Hz: Off";
    } else {
      btn.textContent = "Auto 1 Hz: On";
      sendVirtualSnapshot();
      state.autoTimer = setInterval(() => sendVirtualSnapshot(), 1000);
    }
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const p = btn.getAttribute("data-preset");
      const defaults = {
        green: { w: 1120, t: 20.0, p: 1014.0, gas: 46000 },
        yellow: { w: 1080, t: 25.0, p: 1013.2, gas: 41000 },
        ripe: { w: 1030, t: 29.0, p: 1012.0, gas: 33000 },
        overripe: { w: 960, t: 33.0, p: 1010.5, gas: 21000 },
      }[p];
      if (defaults) {
        document.getElementById("v-weight").value = defaults.w;
        document.getElementById("v-temp").value = defaults.t;
        document.getElementById("v-pressure").value = defaults.p;
        document.getElementById("v-gas").value = defaults.gas;
        syncLabels();
      }
      const blob = await makePresetBananaBlob(p);
      await sendVirtualSnapshot(blob);
    });
  });

  document.getElementById("v-photo-input").addEventListener("change", () => sendVirtualSnapshot());
}

function connectWS() {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${window.location.host}/ws/demo/hardware`);
  ws.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data);
      if (msg.event === "hw_state_update") renderSnapshot(msg.data);
      if (msg.event === "hw_serial_status" && state.snapshot) {
        state.snapshot.serial_status = msg.data;
        renderSnapshot(state.snapshot);
      }
    } catch (_) {}
  };
  ws.onclose = () => setTimeout(connectWS, 2500);
  state.ws = ws;
}

async function init() {
  bindEvents();
  try {
    const res = await fetch("/api/demo/hardware/state");
    if (res.ok) renderSnapshot(await res.json());
  } catch (err) {
    showError("Unable to reach Section A backend.");
  }
  connectWS();
}

init();
