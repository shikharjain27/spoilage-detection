/**
 * Mock Data Store & Local Simulation Engine
 * Seeded with 3 batches (~1.5, 3.0, and 5.0 days left) so ranking and status colors
 * are visibly distinct on first load.
 */

window.MOCK_STORE = {
  meta: {
    mode: "recorded", // "recorded" | "live" | "simulation"
    last_updated: new Date(Date.now() - 10 * 60 * 1000).toISOString(), // 10 min ago
  },
  ambient: {
    temp_c: 27,
    rh_pct: 68,
    air_quality: "Normal",
    ts: new Date(Date.now() - 10 * 60 * 1000).toISOString(),
  },
  sim: {
    play: false,
    speed: 10,
    day: 0,
    temp_c: 27,
    rh_pct: 68,
  },
  batches: [
    {
      batch_id: "B2",
      name: "Batch 2",
      product: "Banana",
      tray: 2,
      initial_weight_g: 1200,
      current_weight_g: 1128,
      start_date: new Date(Date.now() - 4 * 86400000).toISOString().slice(0, 10),
      base_days_left: 1.5,
      days_left: 1.5,
      stage: "Overripe",
      stage_num: 6,
      photo_url: "/static/assets/banana_stage_6.svg",
      weight_trend: [1200, 1188, 1172, 1158, 1144, 1134, 1128],
      batch_status: "active",
      sold_on: null,
      sensor_fault: false,
      photo_history: [
        { day: "Day 1", stage: "Yellow", photo_url: "/static/assets/banana_stage_4.svg" },
        { day: "Day 2", stage: "Ripe", photo_url: "/static/assets/banana_stage_5.svg" },
        { day: "Day 3", stage: "Overripe", photo_url: "/static/assets/banana_stage_6.svg" },
      ],
      days_history: [4.8, 4.1, 3.4, 2.8, 2.2, 1.8, 1.5],
    },
    {
      batch_id: "B3",
      name: "Batch 3",
      product: "Banana",
      tray: 3,
      initial_weight_g: 1050,
      current_weight_g: 1018,
      start_date: new Date(Date.now() - 2 * 86400000).toISOString().slice(0, 10),
      base_days_left: 3.0,
      days_left: 3.0,
      stage: "Ripe",
      stage_num: 4,
      photo_url: "/static/assets/banana_stage_4.svg",
      weight_trend: [1050, 1046, 1041, 1035, 1029, 1023, 1018],
      batch_status: "active",
      sold_on: null,
      sensor_fault: false,
      photo_history: [
        { day: "Day 1", stage: "Green", photo_url: "/static/assets/banana_stage_2.svg" },
        { day: "Day 2", stage: "Yellow", photo_url: "/static/assets/banana_stage_3.svg" },
        { day: "Day 3", stage: "Ripe", photo_url: "/static/assets/banana_stage_4.svg" },
      ],
      days_history: [5.5, 5.0, 4.5, 4.1, 3.7, 3.3, 3.0],
    },
    {
      batch_id: "B1",
      name: "Batch 1",
      product: "Banana",
      tray: 1,
      initial_weight_g: 980,
      current_weight_g: 968,
      start_date: new Date(Date.now() - 1 * 86400000).toISOString().slice(0, 10),
      base_days_left: 5.0,
      days_left: 5.0,
      stage: "Green",
      stage_num: 2,
      photo_url: "/static/assets/banana_stage_2.svg",
      weight_trend: [980, 978, 976, 974, 972, 970, 968],
      batch_status: "active",
      sold_on: null,
      sensor_fault: false,
      photo_history: [
        { day: "Day 1", stage: "Green", photo_url: "/static/assets/banana_stage_1.svg" },
        { day: "Day 2", stage: "Green", photo_url: "/static/assets/banana_stage_2.svg" },
      ],
      days_history: [6.8, 6.4, 6.1, 5.8, 5.5, 5.2, 5.0],
    },
  ],
  alerts: [
    {
      id: 1,
      batch_id: "B2",
      type: "sell_today",
      day_group: "Today",
      message: "Batch 2 turned riper since yesterday",
      time_ago: "2h ago",
      ts: new Date(Date.now() - 2 * 3600000).toISOString(),
    },
    {
      id: 2,
      batch_id: "B3",
      type: "sell_today",
      day_group: "Today",
      message: "Batch 3 moved up in urgency",
      time_ago: "5h ago",
      ts: new Date(Date.now() - 5 * 3600000).toISOString(),
    },
    {
      id: 3,
      batch_id: "B1",
      type: "data_problem",
      day_group: "Yesterday",
      message: "Camera check delayed; showing last clear photo",
      time_ago: "1d ago",
      ts: new Date(Date.now() - 24 * 3600000).toISOString(),
    },
  ],
};

window.computeStatusFromDays = function (daysLeft) {
  if (daysLeft <= 2.0) return "sell_today";
  if (daysLeft <= 4.0) return "sell_soon";
  return "fine";
};

window.recomputeSimulationMock = function () {
  const sim = window.MOCK_STORE.sim;
  const tempFactor = Math.pow(2.0, (sim.temp_c - 27.0) / 10.0);
  const rhPenalty = sim.rh_pct > 85 ? 1.15 : sim.rh_pct < 55 ? 1.1 : 1.0;
  const rate = tempFactor * rhPenalty;

  window.MOCK_STORE.batches.forEach((b) => {
    if (b.batch_status !== "active") return;
    const raw = Math.max(0.2, b.base_days_left - sim.day * 0.65 * rate);
    b.days_left = Math.round(raw * 10) / 10;
    const approxStage = Math.min(7, Math.max(1, Math.round(7 - b.days_left)));
    b.stage_num = approxStage;
    b.stage =
      approxStage <= 2 ? "Green" :
      approxStage <= 3 ? "Yellow" :
      approxStage <= 5 ? "Ripe" :
      approxStage === 6 ? "Overripe" : "Spoiling";
    b.photo_url = `/static/assets/banana_stage_${approxStage}.svg`;
  });

  window.MOCK_STORE.ambient.temp_c = sim.temp_c;
  window.MOCK_STORE.ambient.rh_pct = sim.rh_pct;
  window.MOCK_STORE.ambient.air_quality = sim.temp_c > 32 || sim.day >= 4 ? "High" : sim.temp_c > 29 || sim.day >= 2 ? "Rising" : "Normal";
};
