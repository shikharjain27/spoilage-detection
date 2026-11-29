/**
 * Thin API Layer — Mock-First with Live FastAPI Backend Adapter
 * Set `localStorage.setItem("sellfirst_use_live_api", "true")` to point at the real backend.
 */

window.API = {
  useLiveBackend() {
    return localStorage.getItem("sellfirst_use_live_api") === "true";
  },

  async getMeta() {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch("/api/meta");
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    return { ...window.MOCK_STORE.meta };
  },

  async getRanking(status = "active") {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch(`/api/ranking?status=${status}`);
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    return window.MOCK_STORE.batches
      .filter((b) => b.batch_status === status)
      .map((b) => ({
        ...b,
        status: window.computeStatusFromDays(b.days_left),
      }))
      .sort((a, b) => a.days_left - b.days_left);
  },

  async getBatchDetail(batchId) {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch(`/api/batches/${batchId}`);
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    const b = window.MOCK_STORE.batches.find((item) => item.batch_id === batchId);
    if (!b) return null;
    const lossSeries = b.weight_trend.map((w, i) => ({
      ts: `D${i + 1}`,
      value: Math.round(((b.initial_weight_g - w) / b.initial_weight_g) * 1000) / 10,
    }));
    const daysSeries = (b.days_history || [5, 4, 3, 2, b.days_left]).map((v, i) => ({
      ts: `D${i + 1}`,
      value: v,
    }));
    const ambientSeries = [25, 26, 27, 28, 27, 26, window.MOCK_STORE.ambient.temp_c].map((t, i) => ({
      ts: `D${i + 1}`,
      temp_c: t,
      rh_pct: 66 + (i % 4),
    }));
    return {
      ...b,
      status: window.computeStatusFromDays(b.days_left),
      signals: [
        window.t("how_we_know_body"),
      ],
      charts: {
        weight_lost: lossSeries,
        days_left: daysSeries,
        ambient: ambientSeries,
      },
    };
  },

  async getAmbient() {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch("/api/ambient");
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    return { ...window.MOCK_STORE.ambient };
  },

  async getAlerts() {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch("/api/alerts");
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    return [...window.MOCK_STORE.alerts];
  },

  async createBatch(payload) {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch("/api/batches", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: payload.batch_id,
            name: payload.name,
            initial_weight_g: Number(payload.initial_weight_g),
            source_type: window.MOCK_STORE.meta.mode === "live" ? "live" : "simulated",
            status: "active",
          }),
        });
        if (res.ok) return await res.json();
      } catch (_) {}
    }

    const stageMap = { Green: 2, Yellow: 3, Ripe: 5 };
    const stageWord = payload.ripeness || "Green";
    const stageNum = stageMap[stageWord] || 2;
    const baseDays = stageWord === "Ripe" ? 2.0 : stageWord === "Yellow" ? 3.5 : 5.5;
    const id = payload.batch_id || `B${window.MOCK_STORE.batches.length + 1}`;

    const existing = window.MOCK_STORE.batches.find((b) => b.batch_id === id);
    if (existing) {
      existing.name = payload.name;
      existing.initial_weight_g = Number(payload.initial_weight_g);
      existing.current_weight_g = Number(payload.initial_weight_g);
      existing.tray = Number(payload.tray || 1);
      existing.start_date = payload.start_date;
      existing.stage = stageWord;
      existing.stage_num = stageNum;
      existing.photo_url = `/static/assets/banana_stage_${stageNum}.svg`;
    } else {
      window.MOCK_STORE.batches.push({
        batch_id: id,
        name: payload.name,
        product: "Banana",
        tray: Number(payload.tray || 1),
        initial_weight_g: Number(payload.initial_weight_g),
        current_weight_g: Number(payload.initial_weight_g),
        start_date: payload.start_date || new Date().toISOString().slice(0, 10),
        base_days_left: baseDays,
        days_left: baseDays,
        stage: stageWord,
        stage_num: stageNum,
        photo_url: `/static/assets/banana_stage_${stageNum}.svg`,
        weight_trend: [Number(payload.initial_weight_g), Number(payload.initial_weight_g)],
        batch_status: "active",
        sold_on: null,
        sensor_fault: false,
        photo_history: [{ day: "Day 1", stage: stageWord, photo_url: `/static/assets/banana_stage_${stageNum}.svg` }],
        days_history: [baseDays],
      });
    }
    return { status: "success", batch_id: id };
  },

  async markSold(batchId) {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch(`/api/batches/${batchId}/sold`, { method: "POST" });
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    const b = window.MOCK_STORE.batches.find((item) => item.batch_id === batchId);
    if (b) {
      b.batch_status = "sold";
      b.sold_on = new Date().toISOString().slice(0, 10);
    }
    return { status: "success", batch_id: batchId };
  },

  async deleteBatch(batchId) {
    if (this.useLiveBackend()) {
      try {
        const res = await fetch(`/api/batches/${batchId}`, { method: "DELETE" });
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    window.MOCK_STORE.batches = window.MOCK_STORE.batches.filter((item) => item.batch_id !== batchId);
    return { status: "success" };
  },

  async simControl(params) {
    Object.assign(window.MOCK_STORE.sim, params);
    window.MOCK_STORE.meta.mode = "simulation";
    window.MOCK_STORE.meta.last_updated = new Date().toISOString();
    window.recomputeSimulationMock();

    if (this.useLiveBackend()) {
      try {
        await fetch("/api/sim/control", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(params),
        });
      } catch (_) {}
    }
    return { ...window.MOCK_STORE.sim };
  },

  async simAddVirtualBatch(referenceId, startOffset) {
    if (this.useLiveBackend()) {
      try {
        await fetch("/api/sim/batches", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reference_id: referenceId, start_offset: startOffset }),
        });
      } catch (_) {}
    }
    const baseDays = Math.max(0.5, 6.0 - Number(startOffset));
    const id = `V${window.MOCK_STORE.batches.length + 1}`;
    window.MOCK_STORE.batches.push({
      batch_id: id,
      name: `${referenceId} (+${startOffset}d)`,
      product: "Banana",
      tray: 1,
      initial_weight_g: 1000,
      current_weight_g: 970,
      start_date: new Date().toISOString().slice(0, 10),
      base_days_left: baseDays,
      days_left: baseDays,
      stage: baseDays <= 2 ? "Overripe" : baseDays <= 4 ? "Ripe" : "Green",
      stage_num: baseDays <= 2 ? 6 : baseDays <= 4 ? 4 : 2,
      photo_url: `/static/assets/banana_stage_${baseDays <= 2 ? 6 : baseDays <= 4 ? 4 : 2}.svg`,
      weight_trend: [1000, 985, 970],
      batch_status: "active",
      sold_on: null,
      sensor_fault: false,
      photo_history: [],
      days_history: [baseDays],
    });
    window.recomputeSimulationMock();
    return { status: "success", batch_id: id };
  },

  async switchMode(mode) {
    window.MOCK_STORE.meta.mode = mode;
    if (mode === "recorded") {
      // Reset to seeded recorded run
      window.MOCK_STORE.sim.day = 0;
      window.MOCK_STORE.sim.temp_c = 27;
      window.MOCK_STORE.sim.rh_pct = 68;
      window.MOCK_STORE.batches.forEach((b) => {
        b.days_left = b.base_days_left;
      });
      window.MOCK_STORE.ambient = { temp_c: 27, rh_pct: 68, air_quality: "Normal", ts: new Date().toISOString() };
      if (this.useLiveBackend()) {
        try { await fetch("/api/recorded-run/load", { method: "POST" }); } catch (_) {}
      }
    }
    return { ...window.MOCK_STORE.meta };
  },
};
