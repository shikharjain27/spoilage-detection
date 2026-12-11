/**
 * Upgraded Cinematic Landing Page Choreography — SELL-FIRST
 * Combines real-time 3D ripeness shader, Smoothie Slider stage-flood carousel,
 * Mindora frosted telemetry HUD, and Cast & Render blur-rise entrance.
 */

import * as THREE from "three";
import { createBananaScene } from "/shared/banana3d.js";

const STAGES = [
  {
    name: "Fresh",
    ghost: "FRESH",
    stageTitle: "Fresh Green",
    sub: "Firm peel · low respiration",
    days: "6.5",
    urgency: "HOLD · FINE",
    urgencyClass: "",
    eyebrow: "STAGE 01 / 04 · POST-HARVEST MONITOR",
    r: 0,
    pill: "#2F6B2A",
    sh: "#17361A",
    left: stage0LeftSVG,
    right: stage0RightSVG,
  },
  {
    name: "Ripe",
    ghost: "RIPE",
    stageTitle: "Peak Yellow",
    sub: "Sweet aroma · ethylene rising",
    days: "3.2",
    urgency: "SELL SOON",
    urgencyClass: "is-soon",
    eyebrow: "STAGE 02 / 04 · ACTIVE RIPENING",
    r: 1,
    pill: "#1E2A3A",
    sh: "#0E1622",
    left: stage1LeftSVG,
    right: stage1RightSVG,
  },
  {
    name: "Overripe",
    ghost: "OVERRIPE",
    stageTitle: "Sugar-Spotted",
    sub: "Rapid weight drop · sell first",
    days: "1.4",
    urgency: "SELL TODAY",
    urgencyClass: "is-urgent",
    eyebrow: "STAGE 03 / 04 · PRIORITY DISPATCH",
    r: 2,
    pill: "#D4572B",
    sh: "#1E2A3A",
    left: stage2LeftSVG,
    right: stage2RightSVG,
  },
  {
    name: "Spoiling",
    ghost: "SPOILING",
    stageTitle: "Critical Window",
    sub: "Darkened crown · high spoilage risk",
    days: "0.4",
    urgency: "MOVE NOW",
    urgencyClass: "is-urgent",
    eyebrow: "STAGE 04 / 04 · SPOILAGE ALERT",
    r: 3,
    pill: "#6B4330",
    sh: "#1E2A3A",
    left: stage3LeftSVG,
    right: stage3RightSVG,
  },
];

// --- Refined Organic Botanical Stage Art (Subtle Framing Silhouettes) ---
function stage0LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M-20 420 C30 270 150 220 250 275 C160 325 90 385 -20 420Z" fill="#3F7D32" opacity="0.28"/>
    <path d="M40 420 C110 300 220 275 305 320 C225 360 150 400 40 420Z" fill="#70A847" opacity="0.24"/>
    <circle cx="95" cy="245" r="46" fill="none" stroke="#3F7D32" stroke-opacity="0.16" stroke-width="1.5"/>
  </svg>`;
}

function stage0RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <circle cx="310" cy="145" r="76" fill="#FBE3A0" opacity="0.45"/>
    <path d="M120 420 C210 315 330 295 430 345 L430 420Z" fill="#9BBF86" opacity="0.32"/>
    <circle cx="290" cy="150" r="108" fill="none" stroke="#3F7D32" stroke-opacity="0.12" stroke-width="1.5"/>
  </svg>`;
}

function stage1LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M-10 420 C50 270 175 235 265 290 C175 340 100 390 -10 420Z" fill="#A96B00" opacity="0.18"/>
    <path d="M70 420 C135 320 235 295 315 335 C235 375 160 405 70 420Z" fill="#F3C93A" opacity="0.34"/>
  </svg>`;
}

function stage1RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <circle cx="315" cy="140" r="82" fill="#FD855C" opacity="0.28"/>
    <path d="M110 420 C215 310 335 290 430 340 L430 420Z" fill="#82C4EC" opacity="0.26"/>
    <circle cx="315" cy="140" r="112" fill="none" stroke="#A96B00" stroke-opacity="0.14" stroke-width="1.5"/>
  </svg>`;
}

function stage2LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M-15 420 C55 275 170 245 255 300 C170 345 95 390 -15 420Z" fill="#D4572B" opacity="0.2"/>
    <circle cx="155" cy="285" r="5" fill="#3B2616" opacity="0.25"/>
    <circle cx="190" cy="302" r="3.5" fill="#3B2616" opacity="0.25"/>
    <circle cx="130" cy="315" r="4" fill="#3B2616" opacity="0.2"/>
  </svg>`;
}

function stage2RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <circle cx="315" cy="175" r="78" fill="#D4572B" opacity="0.24"/>
    <path d="M115 420 C225 315 340 300 430 350 L430 420Z" fill="#E07A5F" opacity="0.24"/>
  </svg>`;
}

function stage3LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M-15 420 C50 295 160 270 235 320 C155 360 85 395 -15 420Z" fill="#6B4330" opacity="0.26"/>
    <circle cx="120" cy="270" r="64" fill="none" stroke="#6B4330" stroke-opacity="0.16" stroke-width="1.5"/>
  </svg>`;
}

function stage3RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M315 95 a44 44 0 1 0 40 64 a35 35 0 1 1 -40 -64z" fill="#F6D867" opacity="0.45"/>
    <path d="M120 420 C225 325 340 310 430 355 L430 420Z" fill="#6B4330" opacity="0.25"/>
  </svg>`;
}

// --- Main Initialization ---
window.history.scrollRestoration = "manual";
window.scrollTo(0, 0);

const isTouch = "ontouchstart" in window || navigator.maxTouchPoints > 0;
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
if (!isTouch && !prefersReducedMotion) {
  document.documentElement.classList.add("desktop-non-touch");
}

gsap.registerPlugin(ScrollTrigger);

// Build 8 wheel steps
const wheelEl = document.getElementById("hero-wheel");
for (let i = 0; i < 8; i++) {
  const st = STAGES[i % 4];
  const step = document.createElement("div");
  step.className = `step${i === 0 ? " playing" : ""}`;
  step.style.transform = `rotate(${45 * i}deg)`;

  const leftInner = `<div class="art">${st.left()}</div>`;
  const rightInner = `<div class="art">${st.right()}</div>`;

  step.innerHTML = `
    <div class="stepChild">
      <div class="half g">${i === 0 ? `<div class="introG">${leftInner}</div>` : leftInner}</div>
      <div class="half d">${i === 0 ? `<div class="introD">${rightInner}</div>` : rightInner}</div>
    </div>
  `;
  wheelEl.appendChild(step);
}

// Build rainbow finale letters ("SELL IT" / "FIRST.")
const finaleEl = document.getElementById("finale-rainbow");
if (finaleEl) {
  const lines = ["SELL IT", "FIRST."];
  let cIdx = 0;
  finaleEl.innerHTML = lines
    .map(
      (ln) =>
        `<div>${[...ln]
          .map((ch) => {
            if (ch === " ") return `<span style="display:inline-block">&nbsp;</span>`;
            const cls = `c${(cIdx++ % 6) + 1}`;
            return `<span class="${cls}">${ch}</span>`;
          })
          .join("")}</div>`
    )
    .join("");
}

// Build .allBulles outline circles
const allBullesEl = document.getElementById("all-bulles");
if (allBullesEl) {
  const pts = [
    [120, 140, 22], [260, 420, 10], [400, 90, 14], [540, 500, 26],
    [700, 200, 9], [860, 460, 18], [980, 110, 12], [1120, 380, 24],
    [1260, 180, 10], [1330, 520, 16], [620, 330, 7], [200, 300, 13],
  ];
  allBullesEl.innerHTML = pts
    .map(([cx, cy, r]) => `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#1E2A3A" stroke-width="1.5"/>`)
    .join("");
}

// Initialize Three.js Banana Hand
const canvasEl = document.getElementById("banana-canvas");
const banana = createBananaScene(canvasEl, { width: window.innerWidth });
const ripeObj = { r: 0 };

function sizeCanvas() {
  const W = window.innerWidth;
  const H = window.innerHeight;
  let size;
  if (W >= 680) {
    size = Math.min(720, Math.max(460, Math.min(W * 0.44, H * 0.72)));
  } else {
    size = Math.min(340, Math.min(W * 0.74, H * 0.38));
  }
  const margin = (H - size) / 2;
  banana.resize(Math.round(size));
  canvasEl.style.width = `${Math.round(size)}px`;
  canvasEl.style.height = `${Math.round(size)}px`;
  return { W, H, size, margin };
}

let dims = sizeCanvas();
let initWidth = window.innerWidth;
window.addEventListener("resize", () => {
  if (Math.abs(window.innerWidth - initWidth) > 80) {
    window.location.reload();
  }
});

// Drive Three.js render every GSAP tick
gsap.ticker.add(() => {
  banana.setRipeness(ripeObj.r);
  banana.render();
});

// --- Stage Switching State ---
let currentStage = 0;
let currentStep = 0;
let rotationHome = 0;
let isSwitching = false;
let autoplayTimer = null;

function setPlayingStep(stepIdx) {
  document.querySelectorAll(".wheel .step").forEach((el, i) => {
    el.classList.toggle("playing", i === ((stepIdx % 8) + 8) % 8);
  });
}

function syncHeroCopyToStage(st, stageIdx) {
  const ghostEl = document.getElementById("hero-ghost-word");
  const eyebrowEl = document.getElementById("hero-eyebrow-text");
  const daysEl = document.getElementById("telemetry-days");
  const titleEl = document.getElementById("telemetry-stage-title");
  const subEl = document.getElementById("telemetry-sub");
  const urgencyEl = document.getElementById("telemetry-urgency");

  if (ghostEl) {
    gsap.to(ghostEl, {
      opacity: 0,
      scale: 0.96,
      duration: 0.2,
      ease: "power2.in",
      onComplete: () => {
        ghostEl.textContent = st.ghost;
        gsap.fromTo(
          ghostEl,
          { opacity: 0, scale: 1.04 },
          { opacity: 0.13, scale: 1, duration: 0.55, ease: "power3.out" }
        );
      },
    });
  }

  if (eyebrowEl) eyebrowEl.textContent = st.eyebrow;
  if (daysEl) daysEl.innerHTML = `${st.days}<span>days</span>`;
  if (titleEl) titleEl.textContent = st.stageTitle;
  if (subEl) subEl.textContent = st.sub;
  if (urgencyEl) {
    urgencyEl.textContent = st.urgency;
    urgencyEl.className = `telemetry-badge ${st.urgencyClass}`.trim();
  }

  document.querySelectorAll(".stage-dot").forEach((dot, idx) => {
    dot.classList.toggle("is-active", idx === stageIdx);
  });
}

function updateStage(dir) {
  if (isSwitching || dir === 0) return;
  isSwitching = true;
  clearTimeout(autoplayTimer);

  currentStage = ((currentStage + dir) % 4 + 4) % 4;
  currentStep += dir;
  const st = STAGES[currentStage];

  syncHeroCopyToStage(st, currentStage);

  // Pill morph
  const pillFace = document.querySelector("#stage-pill .btnOmbre__face");
  const pillMeasure = document.getElementById("pill-measure");
  const pillLabel = document.getElementById("pill-label");
  const oldWidth = pillFace.offsetWidth;
  const oldBg = getComputedStyle(pillFace).backgroundColor;

  pillMeasure.textContent = st.name;
  pillLabel.textContent = st.name;

  setTimeout(() => {
    document.body.dataset.stage = String(currentStage);
  }, 240);

  gsap.fromTo(
    pillFace,
    { width: oldWidth, backgroundColor: oldBg },
    { width: "auto", backgroundColor: st.pill, duration: 0.45, ease: "power4.inOut", clearProps: "width" }
  );
  gsap.fromTo(pillLabel, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.2, delay: 0.18, ease: "power2.in" });

  // Banana hand spin & ripeness tween
  const tlB = gsap.timeline({
    onComplete: () => {
      banana.hand.rotation.y = 0;
      isSwitching = false;
      armAutoplay();
    },
  });
  tlB.to(banana.hand.rotation, { y: 0.6 * Math.PI * dir, duration: 0.28, ease: "power2.in" })
     .to(banana.hand.rotation, { y: 2 * Math.PI * dir, duration: 1.15, ease: "elastic.out(0.34, 0.26)" });
  gsap.to(banana.hand.position, { x: -2.8 * dir, duration: 0.45, yoyo: true, repeat: 1, ease: "power1.inOut" });
  gsap.to(ripeObj, { r: st.r, duration: 1.15, ease: "power2.inOut" });

  // Wheel rotation with overshoot
  rotationHome -= 45 * dir;
  setPlayingStep(currentStep);
  const tlW = gsap.timeline();
  tlW.to(wheelEl, { rotation: rotationHome + 26 * dir, duration: 0.36, ease: "power2.in" })
     .to(wheelEl, { rotation: rotationHome, duration: 1.05, ease: "elastic.out(0.34, 0.26)" });

  setTimeout(() => { isSwitching = false; }, 900);
}

function goToStage(targetIdx) {
  if (targetIdx === currentStage || isSwitching) return;
  let diff = targetIdx - currentStage;
  if (diff > 2) diff -= 4;
  if (diff < -2) diff += 4;
  updateStage(diff);
}

function armAutoplay() {
  clearTimeout(autoplayTimer);
  if (prefersReducedMotion || document.hidden || window.scrollY > window.innerHeight * 0.15) return;
  autoplayTimer = setTimeout(() => {
    if (!document.hidden && window.scrollY <= window.innerHeight * 0.15) {
      updateStage(+1);
    }
  }, 4400);
}

document.querySelector(".heroNext").addEventListener("click", () => updateStage(+1));
document.querySelector(".heroPrev").addEventListener("click", () => updateStage(-1));
document.getElementById("nav-cycle-stage")?.addEventListener("click", () => updateStage(+1));
document.querySelectorAll(".stage-dot").forEach((dot) => {
  dot.addEventListener("click", () => {
    const target = Number(dot.dataset.stageTarget);
    if (!Number.isNaN(target)) goToStage(target);
  });
});

window.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight" && window.scrollY < window.innerHeight * 0.25) updateStage(+1);
  if (e.key === "ArrowLeft" && window.scrollY < window.innerHeight * 0.25) updateStage(-1);
});

document.addEventListener("visibilitychange", () => {
  if (document.hidden) clearTimeout(autoplayTimer);
  else armAutoplay();
});

// Non-blocking optional live ambient hydration from FastAPI backend
(async function hydrateRoomTelemetry() {
  const roomEl = document.getElementById("telemetry-room-text");
  if (!roomEl) return;
  try {
    const controller = new AbortController();
    const tid = setTimeout(() => controller.abort(), 1400);
    const res = await fetch("/api/ambient", { signal: controller.signal });
    clearTimeout(tid);
    if (!res.ok) return;
    const data = await res.json();
    if (typeof data.temp_c === "number") {
      const air = (data.air_quality || "Normal").toUpperCase();
      const press = typeof data.pressure_hpa === "number" ? `${Math.round(data.pressure_hpa)} hPa · ` : "";
      roomEl.textContent = `ROOM ${data.temp_c.toFixed(1)}°C · ${press}AIR ${air}`;
    }
  } catch (_) {
    // Graceful fallback stays rendered
  }
})();

// Mouse follow (desktop non-touch)
if (!isTouch && !prefersReducedMotion) {
  const qx = gsap.quickTo(banana.groupMouse.position, "x", { duration: 0.6, ease: "power3" });
  const qy = gsap.quickTo(banana.groupMouse.position, "y", { duration: 0.6, ease: "power3" });
  const qry = gsap.quickTo(banana.groupMouse.rotation, "y", { duration: 0.6, ease: "power3" });
  const qrx = gsap.quickTo(banana.groupMouse.rotation, "x", { duration: 0.6, ease: "power3" });
  const qrz = gsap.quickTo(banana.groupMouse.rotation, "z", { duration: 0.6, ease: "power3" });

  window.addEventListener("mousemove", (e) => {
    const nx = e.clientX / window.innerWidth - 0.5;
    const ny = e.clientY / window.innerHeight - 0.5;
    qx(2 * nx);
    qy(-3.6 * ny);
    qry(nx / 2);
    qrx((ny * Math.PI) / 12);
    qrz(nx / 10);
  });
}

// Top scroll progress hairline
const scrollMeterEl = document.getElementById("scroll-meter");
function updateScrollMeter() {
  if (!scrollMeterEl) return;
  const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
  const p = Math.min(1, Math.max(0, window.scrollY / maxScroll));
  scrollMeterEl.style.transform = `scaleX(${p.toFixed(4)})`;
}
window.addEventListener("scroll", updateScrollMeter, { passive: true });

// --- Lenis Smooth Scroll (desktop non-touch) ---
let lenis = null;
if (!isTouch && !prefersReducedMotion && window.Lenis) {
  lenis = new window.Lenis({
    duration: 1.35,
    easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
  });
  lenis.stop();
  lenis.on("scroll", () => {
    ScrollTrigger.update();
    updateScrollMeter();
  });
  gsap.ticker.add((t) => lenis.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);
}

// --- ScrollTrigger Timelines (Desktop > 680px) ---
if (window.innerWidth > 680 && !prefersReducedMotion) {
  // Fade hero HUD & ghost word cleanly as scroll begins
  gsap.to([".hero-hud", ".hero-ghost-wrap", ".hero-floor-shadow"], {
    autoAlpha: 0,
    y: -24,
    ease: "power2.in",
    scrollTrigger: {
      trigger: ".part1",
      start: "top top",
      end: () => `${window.innerHeight * 0.55} top`,
      scrub: true,
    },
  });

  // Part 1: Tumble
  const tl1 = gsap.timeline({
    scrollTrigger: { trigger: ".part1", start: "top top", end: "bottom bottom", scrub: true },
    defaults: { ease: "power1.inOut" },
  });
  tl1.to(banana.group.rotation, { x: 1.12 * Math.PI, y: -Math.PI, z: -Math.PI }, 0)
     .to(canvasEl, { y: Math.min(0.48 * dims.size + dims.margin * 0.4, 0.38 * dims.H) }, 0)
     .to(banana.group.position, { z: 20 }, 0)
     .to(banana.camera.position, { y: 8 }, 0)
     .to(".step.playing .half.g", { xPercent: -50, yPercent: -80, rotation: -20, ease: "none" }, 0)
     .to(".step.playing .half.d", { xPercent: 50, yPercent: -80, rotation: 20, ease: "none" }, 0);

  gsap.to(".pillWrap", {
    yPercent: 260,
    duration: 0.35,
    ease: "power4.in",
    scrollTrigger: { trigger: ".part1", start: () => `${window.innerHeight * 0.55} top`, toggleActions: "play none reverse none" },
  });
  gsap.to(".arrows", {
    xPercent: 180,
    duration: 0.35,
    ease: "power4.in",
    scrollTrigger: { trigger: ".part1", start: () => `${window.innerHeight * 0.55} top`, toggleActions: "play none reverse none" },
  });

  // Arc grow
  gsap.fromTo(
    ".arc",
    { scaleY: 0 },
    {
      scaleY: 1,
      ease: "none",
      scrollTrigger: {
        trigger: ".sectionCercle",
        start: () => `top bottom-=${0.06 * window.innerWidth}`,
        end: "top top",
        scrub: true,
      },
    }
  );

  // Part 2: Pinned ring
  const dist = 1.8 * window.innerWidth;
  const storyEl = document.getElementById("story");

  gsap.to("#story-ring", {
    rotation: -130,
    ease: "power1.inOut",
    scrollTrigger: {
      trigger: ".sectionCercle",
      start: "top top",
      end: `+=${dist}`,
      scrub: true,
      pin: true,
      anticipatePin: 1,
      onEnter: () => storyEl.classList.add("story-active"),
      onLeave: () => storyEl.classList.remove("story-active"),
      onEnterBack: () => storyEl.classList.add("story-active"),
      onLeaveBack: () => storyEl.classList.remove("story-active"),
    },
  });

  gsap.to(banana.hand.rotation, {
    y: 2 * Math.PI,
    ease: "power1.inOut",
    scrollTrigger: { trigger: ".sectionCercle", start: "top top", end: `+=${dist}`, scrub: true },
  });

  gsap.fromTo(
    ripeObj,
    { r: 1 },
    {
      r: 3,
      ease: "none",
      scrollTrigger: {
        trigger: ".sectionCercle",
        start: "top top",
        end: `+=${dist}`,
        scrub: true,
        onLeave: firePingRings,
      },
    }
  );

  gsap.fromTo(
    "#all-bulles",
    { xPercent: 20, yPercent: -50 },
    {
      xPercent: 0,
      yPercent: -50,
      ease: "power1.out",
      scrollTrigger: {
        trigger: ".sectionCercle",
        start: () => `top top-=${dist / 2}`,
        end: `+=${dist / 2}`,
        scrub: true,
      },
    }
  );
} else if (!prefersReducedMotion) {
  // Mobile (<= 680px): vertical card scrub
  document.getElementById("story").classList.add("story-active");
  document.querySelectorAll(".etapeBenefice .data").forEach((card) => {
    const rx = (Math.random() - 0.5) * 28;
    const rr = (Math.random() - 0.5) * 6;
    gsap.fromTo(
      card,
      { yPercent: 28, x: rx, rotation: rr },
      {
        yPercent: 0,
        x: 0,
        rotation: 0,
        scrollTrigger: { trigger: card, start: "top bottom", end: "bottom 35%", scrub: true },
      }
    );
  });
}

function firePingRings() {
  if (window.innerWidth <= 768 || prefersReducedMotion) return;
  const svg = document.getElementById("ping-rings-svg");
  if (!svg) return;
  const v = new THREE.Vector3(0, 6, 0);
  banana.hand.localToWorld(v);
  v.project(banana.camera);
  const rect = canvasEl.getBoundingClientRect();
  const cx = rect.left + ((v.x + 1) / 2) * rect.width;
  const cy = rect.top + ((-v.y + 1) / 2) * rect.height;

  svg.innerHTML = "";
  for (let k = 0; k < 9; k++) {
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    const r = 4 + Math.random() * 10;
    c.setAttribute("cx", cx);
    c.setAttribute("cy", cy);
    c.setAttribute("r", r);
    c.setAttribute("fill", "none");
    c.setAttribute("stroke", "#1E2A3A");
    c.setAttribute("stroke-width", "1.6");
    svg.appendChild(c);

    gsap.fromTo(
      c,
      { scale: 0.3, opacity: 0, transformOrigin: "center" },
      {
        x: (Math.random() - 0.5) * 160,
        y: -(90 + Math.random() * 190),
        scale: 1,
        opacity: 1,
        duration: 1.1 + Math.random() * 0.9,
        delay: 0.1 + 0.08 * k,
        ease: "power2.out",
        onComplete: () => gsap.to(c, { opacity: 0, duration: 0.35 }),
      }
    );
  }
}

// --- Snappy Load Intro & Hero Blur-Rise Entrance ---
let entranceHandedOff = false;

function runEntrance() {
  const introEl = document.getElementById("intro");
  const wipeEl = document.getElementById("wipe");

  if (prefersReducedMotion) {
    if (introEl) introEl.remove();
    if (wipeEl) wipeEl.remove();
    document.body.classList.remove("locked");
    gsap.set(".mainCanvas", { xPercent: -50, yPercent: -50, y: 0 });
    gsap.set(".pillWrap", { xPercent: -50, yPercent: 0 });
    return;
  }

  // Wrap letters in #intro-headline
  const headline = document.getElementById("intro-headline");
  const letters = [];
  headline.querySelectorAll(".line").forEach((lineEl) => {
    const text = lineEl.textContent;
    lineEl.innerHTML = "";
    [...text].forEach((ch) => {
      const span = document.createElement("span");
      span.className = "lettre";
      span.innerHTML = ch === " " ? "&nbsp;" : ch;
      lineEl.appendChild(span);
      letters.push(span);
    });
  });

  // Build 10 geometric sparkles
  const sparklesWrap = document.getElementById("intro-sparkles");
  const sparkles = [];
  for (let k = 0; k < 10; k++) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 40 40");
    svg.classList.add("etoile");
    svg.style.left = `${10 + Math.random() * 80}%`;
    svg.style.top = `${10 + Math.random() * 80}%`;
    if (k % 3 === 0) {
      svg.innerHTML = `<path d="M20 0 C22 14 26 18 40 20 C26 22 22 26 20 40 C18 26 14 22 0 20 C14 18 18 14 20 0Z" fill="#1E2A3A"/>`;
    } else {
      svg.innerHTML = `<circle cx="20" cy="20" r="18" fill="none" stroke="#1E2A3A" stroke-width="2.2"/>`;
    }
    sparklesWrap.appendChild(svg);
    sparkles.push(svg);
  }

  // Build 11 flood wipe circles
  const diag = Math.hypot(window.innerWidth, window.innerHeight);
  const wipePts = [
    [0.5, 1.05, 1.1], [0.15, 1, 0.55], [0.85, 1.02, 0.6], [0.32, 0.78, 0.45],
    [0.7, 0.8, 0.5], [0.05, 0.6, 0.4], [0.95, 0.55, 0.42], [0.5, 0.5, 0.9],
    [0.25, 0.3, 0.5], [0.78, 0.25, 0.55], [0.5, 0.05, 0.7],
  ];
  const wipeCircles = wipePts.map(([fx, fy, fs]) => {
    const d = document.createElement("div");
    d.className = "wipe-circle";
    const size = diag * fs;
    d.style.width = `${size}px`;
    d.style.height = `${size}px`;
    d.style.left = `${fx * 100}%`;
    d.style.top = `${fy * 100}%`;
    wipeEl.appendChild(d);
    return d;
  });

  // Initial hero states
  gsap.set(".header", { yPercent: -100 });
  gsap.set(".arrows", { xPercent: 160 });
  gsap.set(".pillWrap", { xPercent: -50, yPercent: 260 });
  gsap.set(".hero-ghost-word", { opacity: 0, scale: 0.92 });
  gsap.set(".hero-reveal", { opacity: 0, y: 26, filter: "blur(10px)" });
  gsap.set(".mainCanvas", { xPercent: -50, yPercent: -50, y: window.innerHeight * 0.65 });
  gsap.set(banana.group.rotation, { x: 0.3 * Math.PI, y: 2 * Math.PI, z: 0.2 * Math.PI });
  gsap.set(".introG", { xPercent: -100, rotation: -35 });
  gsap.set(".introD", { xPercent: 100, rotation: 35 });

  // Snappy 1.25s Kinetic Intro
  const rainbowCols = ["c1", "c2", "c3", "c5", "c4", "c6"];
  letters.forEach((lt, i) => {
    const startT = 0.08 + 0.025 * i;
    gsap.to(lt, { scale: 1, duration: 0.42, delay: startT, ease: "elastic.out(1.6, 0.55)" });
    rainbowCols.forEach((cls, stepIdx) => {
      setTimeout(() => {
        if (entranceHandedOff) return;
        lt.classList.remove(...rainbowCols);
        lt.classList.add(cls);
      }, startT * 1000 + stepIdx * 36);
    });
    setTimeout(() => {
      if (entranceHandedOff) return;
      lt.classList.remove(...rainbowCols);
      lt.style.color = "#1E2A3A";
    }, startT * 1000 + rainbowCols.length * 36);
  });

  gsap.to(".sideTags span", {
    autoAlpha: 1,
    y: 0,
    duration: 0.55,
    delay: 0.35,
    stagger: 0.08,
    ease: "power3.out",
  });

  sparkles.forEach((sp, k) => {
    gsap.fromTo(
      sp,
      { y: 120, rotation: (Math.random() - 0.5) * 360, scale: 0.5, opacity: 0 },
      {
        y: 0,
        rotation: 0,
        scale: 1 - Math.random() * 0.35,
        opacity: 0.85,
        duration: 0.85,
        delay: 0.25 + 0.04 * k,
        ease: "power3.out",
      }
    );
  });

  const wipeTween = gsap.to(wipeCircles, {
    scale: 1,
    duration: 0.42,
    delay: 0.88,
    stagger: 0.022,
    ease: "power3.out",
  });

  function handOffToHero(immediate = false) {
    if (entranceHandedOff) return;
    entranceHandedOff = true;
    wipeTween.kill();

    if (introEl) introEl.style.display = "none";
    if (wipeEl) {
      if (immediate) {
        wipeEl.remove();
      } else {
        gsap.to(wipeEl, { opacity: 0, duration: 0.22, onComplete: () => wipeEl.remove() });
      }
    }

    const d = immediate ? 0 : 0.12;
    gsap.to(banana.group.rotation, { x: 0, y: 0, z: 0, duration: 0.95, delay: d, ease: "power3.out" });
    gsap.to(".mainCanvas", {
      y: 0,
      duration: 0.95,
      delay: d,
      ease: "elastic.out(0.95, 0.78)",
      onComplete: () => {
        document.body.classList.remove("locked");
        if (lenis) lenis.start();
        armAutoplay();
      },
    });
    gsap.to(".hero-ghost-word", {
      opacity: 0.13,
      scale: 1,
      duration: 1.0,
      delay: d + 0.05,
      ease: "power3.out",
    });
    gsap.to([".introG", ".introD"], {
      xPercent: 0,
      rotation: 0,
      duration: 0.95,
      delay: d + 0.15,
      stagger: 0.08,
      ease: "power3.out",
    });
    gsap.to(".header", { yPercent: 0, duration: 0.6, delay: d + 0.1, ease: "power3.out" });
    gsap.to(".hero-reveal", {
      opacity: 1,
      y: 0,
      filter: "blur(0px)",
      duration: 0.85,
      delay: d + 0.18,
      stagger: 0.09,
      ease: "power3.out",
      clearProps: "filter,transform",
    });
    gsap.to(".arrows", { xPercent: 0, duration: 0.55, delay: d + 0.3, ease: "power3.out" });
    gsap.to(".pillWrap", { yPercent: 0, duration: 0.55, delay: d + 0.3, ease: "power3.out" });

    // Safety net: ensure scroll unlocks even if an animation is interrupted
    setTimeout(() => {
      document.body.classList.remove("locked");
      if (lenis) lenis.start();
    }, 1200);
  }

  document.getElementById("intro-skip")?.addEventListener("click", () => handOffToHero(true));
  window.addEventListener("keydown", (e) => {
    if (!entranceHandedOff && (e.key === "Escape" || e.key === " " || e.key === "Enter")) {
      handOffToHero(true);
    }
  });

  setTimeout(() => handOffToHero(false), 1280);
}

let entranceStarted = false;
function startOnce() {
  if (entranceStarted) return;
  entranceStarted = true;
  runEntrance();
}

if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(startOnce);
  setTimeout(startOnce, 1200); // fail-safe if font promise stalls
} else {
  window.addEventListener("load", startOnce);
}
