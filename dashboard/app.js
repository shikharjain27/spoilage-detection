/**
 * Post-Harvest Spoilage Prediction & Sell-First Advisor
 * Interactive Web Dashboard & Real-Time Engine Client
 */

let climateChart = null;
let weightChart = null;
let ws = null;
let currentMode = "simulated";
let currentSpeed = 60;

// Initialize on page load
document.addEventListener("DOMContentLoaded", () => {
  initCharts();
  connectWebSocket();
  fetchInitialData();
});

// --- WebSocket Connection ---
function connectWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/live`;

  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    document.getElementById("connection-status").textContent = "Live Connected";
    document.getElementById("connection-status").parentElement.style.background = "#ecfdf5";
    document.getElementById("connection-status").parentElement.style.color = "#065f46";
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      handleWebSocketMessage(msg);
    } catch (e) {
      console.error("Error parsing WebSocket message:", e);
    }
  };

  ws.onclose = () => {
    document.getElementById("connection-status").textContent = "Disconnected (Reconnecting...)";
    document.getElementById("connection-status").parentElement.style.background = "#fef2f2";
    document.getElementById("connection-status").parentElement.style.color = "#991b1b";
    setTimeout(connectWebSocket, 3000);
  };
}

function handleWebSocketMessage(msg) {
  if (msg.event === "initial_state") {
    if (msg.data.latest_ambient) updateAmbientMetrics(msg.data.latest_ambient);
    if (msg.data.batches) renderLeaderboard(msg.data.batches);
  } else if (msg.event === "ambient_telemetry") {
    updateAmbientMetrics(msg.data);
    appendClimateChartPoint(msg.data.ts, msg.data.temp_c, msg.data.rh_pct);
  } else if (msg.event === "leaderboard_update" || msg.event === "simulation_stepped") {
    fetchBatchData();
    if (msg.data && msg.data.telemetry) updateAmbientMetrics(msg.data.telemetry);
  } else if (msg.event === "notification_dispatched") {
    // Show toast or modal
    console.log("New alert dispatched:", msg.data);
  }
}

// --- REST API Data Fetching ---
async function fetchInitialData() {
  await fetchAmbientMetrics();
  await fetchBatchData();
  await loadHistory(24);
}

async function fetchAmbientMetrics() {
  try {
    const res = await fetch("/api/telemetry/latest");
    const data = await res.json();
    if (data.temp_c !== undefined) {
      updateAmbientMetrics(data);
    }
  } catch (e) {
    console.error("Error fetching latest telemetry:", e);
  }
}

async function fetchBatchData() {
  try {
    const res = await fetch("/api/batches");
    const batches = await res.json();
    renderLeaderboard(batches);
    updateBatchCount(batches.length);
  } catch (e) {
    console.error("Error fetching batch data:", e);
  }
}

function updateAmbientMetrics(data) {
  const tempEl = document.getElementById("val-temp");
  const rhEl = document.getElementById("val-rh");
  const gasEl = document.getElementById("val-gas");

  if (tempEl && data.temp_c !== undefined) tempEl.textContent = data.temp_c.toFixed(1);
  if (rhEl && data.rh_pct !== undefined) rhEl.textContent = data.rh_pct.toFixed(1);
  if (gasEl && data.gas_res_ohm !== undefined) gasEl.textContent = (data.gas_res_ohm / 1000.0).toFixed(1);

  // Status captions
  const subTemp = document.getElementById("sub-temp");
  if (subTemp && data.temp_c !== undefined) {
    if (data.temp_c > 30.0) {
      subTemp.textContent = "⚠️ High Heat Stress (Respiration 2x)";
      subTemp.style.color = "var(--critical)";
    } else {
      subTemp.textContent = "Optimal Storage (~20°C)";
      subTemp.style.color = "var(--text-muted)";
    }
  }
}

function updateBatchCount(count) {
  const el = document.getElementById("val-batches");
  if (el) el.textContent = count;
}

// --- Render Sell-First Leaderboard ---
function renderLeaderboard(batches) {
  const container = document.getElementById("leaderboard-cards");
  if (!container) return;

  if (!batches || batches.length === 0) {
    container.innerHTML = '<div class="loading-placeholder">No active banana batches detected.</div>';
    return;
  }

  container.innerHTML = "";

  batches.forEach((b, idx) => {
    const rank = b.urgency_rank || (idx + 1);
    const urgency = (b.recommendation_code === "SELL_NOW" ? "critical" :
                    b.recommendation_code === "DISCOUNT" ? "high" :
                    b.recommendation_code === "NORMAL" ? "moderate" : "low");

    const rslDays = b.predicted_rsl_days !== undefined ? b.predicted_rsl_days : 5.0;
    const rslHours = Math.max(1, Math.round(rslDays * 24));
    const progressWidth = Math.min(100, Math.max(5, (rslDays / 7.0) * 100));

    // XAI factor breakdown formatting
    const factors = b.factor_breakdown || {};
    const tempImpact = factors.temperature ? factors.temperature.impact_summary : "Normal";
    const stageVal = b.ripeness_stage ? b.ripeness_stage.toFixed(1) : "2.0";
    const lossRate = b.daily_loss_rate_pct !== undefined ? b.daily_loss_rate_pct.toFixed(1) : "1.2";

    const card = document.createElement("div");
    card.className = `batch-card ${urgency}`;
    card.innerHTML = `
      <div class="card-top-row">
        <span class="rank-badge">Priority #${rank}</span>
        <span class="urgency-badge badge-${urgency}">${b.recommendation_code || "STABLE"}</span>
      </div>

      <div class="batch-name">${b.id} — ${b.name}</div>

      <div class="rsl-display">
        <div class="rsl-days">${rslDays.toFixed(1)} Days Left</div>
        <div class="rsl-hours">~${rslHours} Hours Remaining</div>
      </div>

      <div class="progress-track">
        <div class="progress-fill ${urgency}" style="width: ${progressWidth}%"></div>
      </div>

      <div class="recommendation-banner">
        <strong>Direct Retail Action:</strong> ${b.recommendation_text || "Maintain standard storage rotation."}
      </div>

      <button class="xai-toggle" onclick="toggleXaiDrawer('${b.id}')">
        <span>🔍 Why this rank? (Explainable AI Breakdown)</span>
      </button>

      <div id="xai-${b.id}" class="xai-drawer">
        <div><strong>Primary Driver:</strong> ${b.primary_driver || "Standard Maturation"}</div>
        <div class="xai-grid">
          <div class="xai-item">
            <strong>Visual Ripeness</strong>
            Stage ${stageVal} / 7.0
          </div>
          <div class="xai-item">
            <strong>Moisture Loss Rate</strong>
            ${lossRate}% / day
          </div>
          <div class="xai-item">
            <strong>Ambient Temp Effect</strong>
            ${tempImpact}
          </div>
          <div class="xai-item">
            <strong>Current Weight</strong>
            ${b.current_weight_g ? b.current_weight_g.toFixed(1) : b.initial_weight_g} g
          </div>
        </div>
      </div>
    `;

    container.appendChild(card);
  });
}

function toggleXaiDrawer(batchId) {
  const drawer = document.getElementById(`xai-${batchId}`);
  if (drawer) {
    drawer.classList.toggle("open");
  }
}

// --- Interactive Simulation Slider Handlers ---
let sliderTimeout = null;
function onSliderChange() {
  const tempOffset = parseFloat(document.getElementById("slider-temp").value);
  const rhOffset = parseFloat(document.getElementById("slider-rh").value);

  document.getElementById("temp-offset-disp").textContent = `${tempOffset >= 0 ? "+" : ""}${tempOffset.toFixed(1)}°C`;
  document.getElementById("rh-offset-disp").textContent = `${rhOffset >= 0 ? "+" : ""}${rhOffset.toFixed(0)}%`;

  clearTimeout(sliderTimeout);
  sliderTimeout = setTimeout(async () => {
    try {
      await fetch(`/api/simulation/control?temp_offset_c=${tempOffset}&rh_offset_pct=${rhOffset}&time_multiplier=${currentSpeed}`, {
        method: "POST"
      });
      // Trigger a step to observe immediate effects
      await stepSimulation();
    } catch (e) {
      console.error("Error setting simulation parameters:", e);
    }
  }, 250);
}

async function setSpeed(speed) {
  currentSpeed = speed;
  const labels = { 1: "1x Realtime", 10: "10x Fast", 60: "60x (1h / min)", 300: "300x Ultra" };
  document.getElementById("speed-disp").textContent = labels[speed] || `${speed}x`;

  document.querySelectorAll(".btn-group .btn-sm").forEach(btn => btn.classList.remove("active"));
  event.target.classList.add("active");

  try {
    const tempOffset = parseFloat(document.getElementById("slider-temp").value);
    const rhOffset = parseFloat(document.getElementById("slider-rh").value);
    await fetch(`/api/simulation/control?temp_offset_c=${tempOffset}&rh_offset_pct=${rhOffset}&time_multiplier=${currentSpeed}`, {
      method: "POST"
    });
  } catch (e) {
    console.error("Error setting speed multiplier:", e);
  }
}

async function stepSimulation() {
  try {
    const res = await fetch("/api/simulation/step", { method: "POST" });
    const data = await res.json();
    if (data.status === "success") {
      if (data.telemetry) updateAmbientMetrics(data.telemetry);
      if (data.batches) renderLeaderboard(data.batches);
    }
  } catch (e) {
    console.error("Error stepping simulation:", e);
  }
}

// --- Vendor Alert Email Preview Modal ---
async function triggerTestAlert() {
  try {
    const res = await fetch("/api/notifications/test?batch_id=B2", { method: "POST" });
    const data = await res.json();

    const modalBody = document.getElementById("modal-email-body");
    // Format into realistic email client card
    modalBody.innerHTML = `
      <div style="background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px; margin-bottom: 16px;">
        <div style="font-size: 13px; margin-bottom: 4px;"><strong>From:</strong> Spoilage Prediction System &lt;alerts@sellfirst.local&gt;</div>
        <div style="font-size: 13px; margin-bottom: 4px;"><strong>To:</strong> Retail Store Manager &lt;${data.recipient}&gt;</div>
        <div style="font-size: 13px;"><strong>Subject:</strong> <span style="color: #991b1b; font-weight: 700;">${data.subject}</span></div>
      </div>
      <div style="white-space: pre-wrap; font-family: monospace; font-size: 12px; background: #ffffff; padding: 16px; border: 1px solid #e2e8f0; border-radius: 6px; max-height: 400px; overflow-y: auto;">
${data.body}
      </div>
    `;

    document.getElementById("email-modal").classList.add("open");
  } catch (e) {
    console.error("Error triggering test notification:", e);
  }
}

function closeModal(event) {
  if (!event || event.target.id === "email-modal" || event.target.classList.contains("close-btn") || event.target.tagName === "BUTTON") {
    document.getElementById("email-modal").classList.remove("open");
  }
}

// --- Image Upload Handler ---
async function handleImageUpload(e) {
  e.preventDefault();
  const fileInput = document.getElementById("image-input");
  const target = document.getElementById("upload-target").value;
  const feedback = document.getElementById("upload-feedback");

  if (!fileInput.files || fileInput.files.length === 0) return;

  const formData = new FormData();
  formData.append("image", fileInput.files[0]);

  feedback.textContent = "Analyzing image and calculating ripeness stages...";
  feedback.style.color = "var(--primary)";

  try {
    const endpoint = target === "composite" ? "/upload/composite" : `/upload/${target}`;
    const res = await fetch(endpoint, {
      method: "POST",
      body: formData,
    });
    const result = await res.json();

    feedback.textContent = "Analysis complete! Shelf-life leaderboard updated.";
    feedback.style.color = "var(--low)";
    await fetchBatchData();
  } catch (err) {
    feedback.textContent = `Upload error: ${err.message}`;
    feedback.style.color = "var(--critical)";
  }
}

// --- Telemetry Charts (Chart.js) ---
function initCharts() {
  const ctxClimate = document.getElementById("climateChart").getContext("2d");
  climateChart = new Chart(ctxClimate, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "Temperature (°C)",
          data: [],
          borderColor: "#ea580c",
          backgroundColor: "rgba(234, 88, 12, 0.1)",
          yAxisID: "y-temp",
          tension: 0.3,
          fill: true,
        },
        {
          label: "Humidity (%)",
          data: [],
          borderColor: "#0284c7",
          backgroundColor: "transparent",
          yAxisID: "y-rh",
          tension: 0.3,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { display: true },
        "y-temp": {
          type: "linear",
          position: "left",
          title: { display: true, text: "Temperature (°C)" },
          min: 15,
          max: 42,
        },
        "y-rh": {
          type: "linear",
          position: "right",
          title: { display: true, text: "Humidity (%)" },
          min: 30,
          max: 100,
          grid: { drawOnChartArea: false }
        }
      }
    }
  });

  const ctxWeight = document.getElementById("weightChart").getContext("2d");
  weightChart = new Chart(ctxWeight, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "B1 Weight (g)",
          data: [],
          borderColor: "#10b981",
          tension: 0.2,
        },
        {
          label: "B2 Weight (g)",
          data: [],
          borderColor: "#f59e0b",
          tension: 0.2,
        },
        {
          label: "B3 Weight (g)",
          data: [],
          borderColor: "#6366f1",
          tension: 0.2,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          title: { display: true, text: "Weight (Grams)" }
        }
      }
    }
  });
}

async function loadHistory(hours) {
  try {
    const res = await fetch(`/api/telemetry/history?hours=${hours}`);
    const history = await res.json();
    if (!history || history.length === 0) return;

    const labels = history.map(h => new Date(h.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    const temps = history.map(h => h.temp_c);
    const rhs = history.map(h => h.rh_pct);

    climateChart.data.labels = labels;
    climateChart.data.datasets[0].data = temps;
    climateChart.data.datasets[1].data = rhs;
    climateChart.update();
  } catch (e) {
    console.error("Error loading telemetry history:", e);
  }
}

function appendClimateChartPoint(ts, temp, rh) {
  if (!climateChart) return;
  const timeLabel = new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

  climateChart.data.labels.push(timeLabel);
  climateChart.data.datasets[0].data.push(temp);
  climateChart.data.datasets[1].data.push(rh);

  if (climateChart.data.labels.length > 30) {
    climateChart.data.labels.shift();
    climateChart.data.datasets[0].data.shift();
    climateChart.data.datasets[1].data.shift();
  }
  climateChart.update();
}

async function switchMode(mode) {
  currentMode = mode;
  document.getElementById("mode-sim-btn").classList.toggle("active", mode === "simulated");
  document.getElementById("mode-field-btn").classList.toggle("active", mode === "recorded");

  const panel = document.getElementById("digital-twin-panel");
  if (panel) {
    panel.style.display = mode === "simulated" ? "block" : "none";
  }

  if (mode === "recorded") {
    // Load pre-recorded multi-day real hardware run into active view
    try {
      await fetch("/api/recorded-run/load", { method: "POST" });
      await fetchInitialData();
      document.getElementById("connection-status").textContent = "Recorded Run Active";
    } catch (e) {
      console.error("Error loading recorded run:", e);
    }
  } else {
    document.getElementById("connection-status").textContent = "Live Connected";
  }
}
