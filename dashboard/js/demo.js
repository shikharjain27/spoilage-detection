/**
 * Independent Dual-Track Demo & Simulation Lab Controller (/demo)
 */

(function () {
  let playTimer = null;
  let isPlaying = false;
  let currentSpeed = 10;
  let demoMode = "simulation"; // "simulation" | "recorded"

  function statusMeta(status) {
    if (status === "sell_today") return { icon: "🔴", label: window.t("status_sell_today") };
    if (status === "sell_soon") return { icon: "🟡", label: window.t("status_sell_soon") };
    return { icon: "🟢", label: window.t("status_fine") };
  }

  function translateAir(air) {
    const map = { Normal: "air_normal", Rising: "air_rising", High: "air_high" };
    return window.t(map[air] || "air_normal");
  }

  function updateChrome() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = window.t(el.getAttribute("data-i18n"));
    });
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-lang") === window.currentLang);
    });

    const badge = document.getElementById("demo-source-badge");
    const banner = document.getElementById("demo-sim-banner");
    const switchBtn = document.getElementById("sim-switch-recorded-btn");

    if (demoMode === "simulation") {
      badge.textContent = window.t("source_simulation");
      banner.classList.remove("hidden");
      switchBtn.textContent = window.t("sim_btn_recorded");
    } else {
      badge.textContent = window.t("source_recorded");
      banner.classList.add("hidden");
      switchBtn.textContent = window.t("sim_btn_sim");
    }

    document.getElementById("sim-play-btn").textContent = isPlaying ? window.t("sim_pause") : window.t("sim_play");
    document.getElementById("sim-day-label").textContent = window.t("sim_day_val", { day: window.MOCK_STORE.sim.day });
    document.getElementById("sim-temp-label").textContent = `${window.MOCK_STORE.sim.temp_c}°C`;
    document.getElementById("sim-rh-label").textContent = `${window.MOCK_STORE.sim.rh_pct}%`;
  }

  async function renderLiveProductMirror() {
    const [ranking, ambient] = await Promise.all([
      window.API.getRanking("active"),
      window.API.getAmbient(),
    ]);

    const container = document.getElementById("demo-live-product-view");
    if (ranking.length === 0) {
      container.innerHTML = `<section class="card"><p>${window.t("empty_batches")}</p></section>`;
      return;
    }

    const top = ranking[0];
    const topMeta = statusMeta(top.status);

    const rowsHtml = ranking
      .map((b, idx) => {
        const sm = statusMeta(b.status);
        return `
        <a href="/#batch/${b.batch_id}" class="batch-row">
          <span class="rank-num">${idx + 1}</span>
          <img src="${b.photo_url}" alt="${b.name}" class="thumb-sm">
          <div class="batch-row-info">
            <div class="batch-row-name">${b.name}</div>
            <div class="batch-row-days">${window.t("days_left_short", { days: b.days_left })}</div>
          </div>
          <span class="status-chip status-${b.status}">${sm.icon} ${sm.label}</span>
        </a>
      `;
      })
      .join("");

    container.innerHTML = `
      <section class="card">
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
      </section>

      <section class="card">
        <h2 class="section-title">${window.t("your_batches_title")}</h2>
        <div class="batch-list">${rowsHtml}</div>
      </section>

      <section class="card">
        <h2 class="section-title">${window.t("storage_room_title")}</h2>
        <div class="room-strip">
          <div class="room-item">
            <div class="room-val">🌡 ${ambient.temp_c}°C</div>
            <div class="room-label">${window.t("label_temp")}</div>
          </div>
          <div class="room-item">
            <div class="room-val">💧 ${ambient.rh_pct}%</div>
            <div class="room-label">${window.t("label_humidity")}</div>
          </div>
          <div class="room-item">
            <div class="room-val">🍃 ${translateAir(ambient.air_quality)}</div>
            <div class="room-label">${window.t("label_air")}</div>
          </div>
        </div>
      </section>
    `;
  }

  async function applySimUpdate() {
    demoMode = "simulation";
    await window.API.simControl({
      play: isPlaying,
      speed: currentSpeed,
      day: Number(document.getElementById("sim-day-slider").value),
      temp_c: Number(document.getElementById("sim-temp-slider").value),
      rh_pct: Number(document.getElementById("sim-rh-slider").value),
    });
    updateChrome();
    await renderLiveProductMirror();
  }

  function togglePlay() {
    isPlaying = !isPlaying;
    clearInterval(playTimer);
    if (isPlaying) {
      const intervalMs = currentSpeed === 100 ? 400 : currentSpeed === 10 ? 900 : 2000;
      playTimer = setInterval(async () => {
        const slider = document.getElementById("sim-day-slider");
        let nextDay = Number(slider.value) + 0.5;
        if (nextDay > 10) nextDay = 0;
        slider.value = String(nextDay);
        await applySimUpdate();
      }, intervalMs);
    }
    updateChrome();
  }

  document.addEventListener("DOMContentLoaded", async () => {
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        window.setLanguage(btn.getAttribute("data-lang"));
        updateChrome();
        renderLiveProductMirror();
      });
    });

    document.getElementById("sim-play-btn").addEventListener("click", togglePlay);

    document.querySelectorAll("[data-speed]").forEach((btn) => {
      btn.addEventListener("click", () => {
        currentSpeed = Number(btn.getAttribute("data-speed"));
        document.querySelectorAll("[data-speed]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        if (isPlaying) {
          togglePlay();
          togglePlay();
        }
      });
    });

    document.getElementById("sim-day-slider").addEventListener("input", applySimUpdate);
    document.getElementById("sim-temp-slider").addEventListener("input", applySimUpdate);
    document.getElementById("sim-rh-slider").addEventListener("input", applySimUpdate);

    document.getElementById("sim-add-virtual-btn").addEventListener("click", async () => {
      const refId = document.getElementById("sim-ref-select").value;
      const offset = Number(document.getElementById("sim-offset-input").value || 0);
      await window.API.simAddVirtualBatch(refId, offset);
      await renderLiveProductMirror();
    });

    document.getElementById("sim-reset-btn").addEventListener("click", async () => {
      isPlaying = false;
      clearInterval(playTimer);
      document.getElementById("sim-day-slider").value = "0";
      document.getElementById("sim-temp-slider").value = "27";
      document.getElementById("sim-rh-slider").value = "68";
      await applySimUpdate();
    });

    document.getElementById("sim-switch-recorded-btn").addEventListener("click", async () => {
      isPlaying = false;
      clearInterval(playTimer);
      if (demoMode === "simulation") {
        demoMode = "recorded";
        await window.API.switchMode("recorded");
      } else {
        demoMode = "simulation";
        await applySimUpdate();
      }
      updateChrome();
      await renderLiveProductMirror();
    });

    await applySimUpdate();
  });
})();
