/**
 * Cinematic Landing Page Choreography — SELL-FIRST
 * Implements Sections 6, 7, 8, and 10 of docs/architecture/design-spec.md.
 */

import * as THREE from "three";
import { createBananaScene } from "/shared/banana3d.js";

const STAGES = [
  { name: "Fresh", r: 0, pill: "#2F6B2A", sh: "#17361A", left: stage0LeftSVG, right: stage0RightSVG },
  { name: "Ripe", r: 1, pill: "#1E2A3A", sh: "#0E1622", left: stage1LeftSVG, right: stage1RightSVG },
  { name: "Overripe", r: 2, pill: "#D4572B", sh: "#1E2A3A", left: stage2LeftSVG, right: stage2RightSVG },
  { name: "Spoiling", r: 3, pill: "#6B4330", sh: "#1E2A3A", left: stage3LeftSVG, right: stage3RightSVG },
];

// --- Inline SVG Stage Art Compositions (Section 3 Fallback) ---
function stage0LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <ellipse cx="110" cy="340" rx="140" ry="70" fill="#70A847" opacity="0.5"/>
    <path d="M20 420 Q80 220 220 260 Q140 360 20 420Z" fill="#3F7D32"/>
    <path d="M80 420 Q160 270 280 310 Q210 390 80 420Z" fill="#5CA443"/>
    <path d="M130 320 Q180 250 240 280 Q200 340 130 320Z" fill="#86B53C" stroke="#1E2A3A" stroke-width="4"/>
    <path d="M160 350 Q210 290 260 320 Q220 370 160 350Z" fill="#86B53C" stroke="#1E2A3A" stroke-width="4"/>
    <path d="M60 240 Q70 200 95 215 Q80 245 60 240Z" fill="#9FD356"/>
  </svg>`;
}

function stage0RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <circle cx="290" cy="140" r="54" fill="#FBE3A0"/>
    <circle cx="274" cy="134" r="4" fill="#1E2A3A"/>
    <circle cx="306" cy="134" r="4" fill="#1E2A3A"/>
    <path d="M278 150 Q290 162 302 150" fill="none" stroke="#1E2A3A" stroke-width="3.5" stroke-linecap="round"/>
    <path d="M140 165 a30 30 0 0 1 55 -10 a24 24 0 0 1 38 22 h-98 a20 20 0 0 1 5 -12z" fill="#F7FAFF"/>
    <path d="M120 420 Q260 270 420 330 L420 420Z" fill="#9BBF86"/>
    <circle cx="220" cy="360" r="8" fill="#F4B6CF"/>
    <circle cx="260" cy="380" r="6" fill="#F6D867"/>
  </svg>`;
}

function stage1LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M10 420 Q90 230 230 270 Q150 370 10 420Z" fill="#7A8B3A"/>
    <path d="M90 310 Q160 220 250 260 Q190 350 90 310Z" fill="#F3C93A" stroke="#1E2A3A" stroke-width="4"/>
    <path d="M115 345 Q185 265 270 300 Q210 380 115 345Z" fill="#F6D867" stroke="#1E2A3A" stroke-width="4"/>
    <circle cx="100" cy="298" r="14" fill="#7A8B3A"/>
  </svg>`;
}

function stage1RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <circle cx="300" cy="135" r="56" fill="#FD855C"/>
    <circle cx="284" cy="129" r="4" fill="#1E2A3A"/>
    <circle cx="316" cy="129" r="4" fill="#1E2A3A"/>
    <path d="M288 146 Q300 158 312 146" fill="none" stroke="#1E2A3A" stroke-width="3.5" stroke-linecap="round"/>
    <path d="M130 155 a32 32 0 0 1 60 -12 a24 24 0 0 1 40 24 h-105 a20 20 0 0 1 5 -12z" fill="#FFFFFF"/>
    <path d="M100 420 Q250 260 420 320 L420 420Z" fill="#82C4EC"/>
  </svg>`;
}

function stage2LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M20 420 Q90 250 210 290 Q140 370 20 420Z" fill="#F4B6CF" opacity="0.7"/>
    <path d="M100 320 Q170 240 255 275 Q195 355 100 320Z" fill="#E9B52C" stroke="#1E2A3A" stroke-width="4"/>
    <circle cx="165" cy="285" r="4" fill="#3B2616"/>
    <circle cx="195" cy="296" r="5" fill="#3B2616"/>
    <circle cx="145" cy="306" r="3" fill="#3B2616"/>
    <circle cx="235" cy="220" r="3" fill="#1E2A3A"/>
    <circle cx="255" cy="238" r="2.5" fill="#1E2A3A"/>
  </svg>`;
}

function stage2RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <circle cx="305" cy="210" r="52" fill="#D4572B" opacity="0.85"/>
    <path d="M150 155 a28 28 0 0 1 54 -10 a22 22 0 0 1 36 22 h-94 a18 18 0 0 1 4 -12z" fill="#FBD3B8"/>
    <path d="M110 420 Q260 280 420 340 L420 420Z" fill="#E07A5F"/>
  </svg>`;
}

function stage3LeftSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M20 420 Q80 280 190 320 Q120 385 20 420Z" fill="#8A5A44"/>
    <path d="M105 335 Q165 270 245 305 Q185 370 105 335Z" fill="#5A3A24" stroke="#1E2A3A" stroke-width="4"/>
    <ellipse cx="165" cy="318" rx="18" ry="8" fill="#3B2616" opacity="0.7"/>
  </svg>`;
}

function stage3RightSVG() {
  return `<svg viewBox="0 0 420 420" aria-hidden="true">
    <path d="M310 105 a40 40 0 1 0 36 58 a32 32 0 1 1 -36 -58z" fill="#F6D867"/>
    <path d="M140 165 a30 30 0 0 1 56 -12 a22 22 0 0 1 38 22 h-98 a18 18 0 0 1 4 -10z" fill="#B8B2C8"/>
    <path d="M110 420 Q260 290 420 340 L420 420Z" fill="#6B4330"/>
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
  const size = W >= 650 ? Math.min(900, Math.max(650, W / 2)) : 0.9 * W;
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

function updateStage(dir) {
  if (isSwitching) return;
  isSwitching = true;
  clearTimeout(autoplayTimer);

  currentStage = ((currentStage + dir) % 4 + 4) % 4;
  currentStep += dir;
  const st = STAGES[currentStage];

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
  }, 300);

  gsap.fromTo(
    pillFace,
    { width: oldWidth, backgroundColor: oldBg },
    { width: "auto", backgroundColor: st.pill, duration: 0.5, ease: "power4.inOut", clearProps: "width" }
  );
  gsap.fromTo(pillLabel, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.2, delay: 0.2, ease: "power2.in" });

  // Banana hand spin & ripeness tween
  const tlB = gsap.timeline({
    onComplete: () => {
      banana.hand.rotation.y = 0;
      isSwitching = false;
      armAutoplay();
    },
  });
  tlB.to(banana.hand.rotation, { y: 0.6 * Math.PI * dir, duration: 0.3, ease: "power2.in" })
     .to(banana.hand.rotation, { y: 2 * Math.PI * dir, duration: 1.3, ease: "elastic.out(0.34, 0.26)" });
  gsap.to(banana.hand.position, { x: -3 * dir, duration: 0.5, yoyo: true, repeat: 1, ease: "power1.inOut" });
  gsap.to(ripeObj, { r: st.r, duration: 1.3, ease: "power2.inOut" });

  // Wheel rotation with overshoot
  rotationHome -= 45 * dir;
  setPlayingStep(currentStep);
  const tlW = gsap.timeline();
  tlW.to(wheelEl, { rotation: rotationHome + 30 * dir, duration: 0.4, ease: "power2.in" })
     .to(wheelEl, { rotation: rotationHome, duration: 1.2, ease: "elastic.out(0.34, 0.26)" });

  setTimeout(() => { isSwitching = false; }, 1000);
}

function armAutoplay() {
  clearTimeout(autoplayTimer);
  if (prefersReducedMotion || document.hidden || window.scrollY > window.innerHeight * 0.15) return;
  autoplayTimer = setTimeout(() => {
    if (!document.hidden && window.scrollY <= window.innerHeight * 0.15) {
      updateStage(+1);
    }
  }, 3600);
}

document.querySelector(".heroNext").addEventListener("click", () => updateStage(+1));
document.querySelector(".heroPrev").addEventListener("click", () => updateStage(-1));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) clearTimeout(autoplayTimer);
  else armAutoplay();
});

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
    qy(-4 * ny);
    qry(nx / 2);
    qrx((ny * Math.PI) / 12);
    qrz(nx / 10);
  });
}

// --- Lenis Smooth Scroll (desktop non-touch) ---
let lenis = null;
if (!isTouch && !prefersReducedMotion && window.Lenis) {
  lenis = new window.Lenis({
    duration: 1.4,
    easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
  });
  lenis.stop();
  lenis.on("scroll", ScrollTrigger.update);
  gsap.ticker.add((t) => lenis.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);

  // Hide wordmark on scroll down, show on scroll up
  let lastY = 0;
  lenis.on("scroll", ({ scroll }) => {
    const wm = document.querySelector(".header .gauche");
    if (scroll > lastY && scroll > 80) {
      gsap.to(wm, { y: -100, duration: 0.3, ease: "power3.in" });
    } else if (scroll < lastY) {
      gsap.to(wm, { y: 0, duration: 0.3, ease: "power3.out" });
    }
    lastY = scroll;
  });
}

// --- ScrollTrigger Timelines (Desktop > 600px) ---
if (window.innerWidth > 600 && !prefersReducedMotion) {
  // Part 1: Tumble
  const tl1 = gsap.timeline({
    scrollTrigger: { trigger: ".part1", start: "top top", end: "bottom bottom", scrub: true },
    defaults: { ease: "power1.inOut" },
  });
  tl1.to(banana.group.rotation, { x: 1.12 * Math.PI, y: -Math.PI, z: -Math.PI }, 0)
     .to(canvasEl, { y: Math.min(0.58 * dims.size + dims.margin, 0.5 * dims.H - 0.1 * dims.size) }, 0)
     .to(banana.group.position, { z: 20 }, 0)
     .to(banana.camera.position, { y: 8 }, 0)
     .to(".step.playing .half.g", { xPercent: -50, yPercent: -80, rotation: -20, ease: "none" }, 0)
     .to(".step.playing .half.d", { xPercent: 50, yPercent: -80, rotation: 20, ease: "none" }, 0);

  gsap.to(".pillWrap", {
    yPercent: 260,
    duration: 0.4,
    ease: "power4.in",
    scrollTrigger: { trigger: ".part1", start: () => `${window.innerHeight} top`, toggleActions: "play none reverse none" },
  });
  gsap.to(".arrows", {
    xPercent: 140,
    duration: 0.4,
    ease: "power4.in",
    scrollTrigger: { trigger: ".part1", start: () => `${window.innerHeight} top`, toggleActions: "play none reverse none" },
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
  // Mobile (<= 600px): vertical card scrub
  document.getElementById("story").classList.add("story-active");
  document.querySelectorAll(".etapeBenefice .data").forEach((card) => {
    const rx = (Math.random() - 0.5) * 40;
    const rr = (Math.random() - 0.5) * 10;
    gsap.fromTo(
      card,
      { yPercent: 40, x: rx, rotation: rr },
      {
        yPercent: 0,
        x: (Math.random() - 0.5) * 16,
        rotation: (Math.random() - 0.5) * 6,
        scrollTrigger: { trigger: card, start: "top bottom", end: "bottom 30%", scrub: true },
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

// --- Load Intro & Hero Entrance (Section 8.1 & 8.2) ---
function runEntrance() {
  const introEl = document.getElementById("intro");
  const wipeEl = document.getElementById("wipe");

  if (prefersReducedMotion) {
    if (introEl) introEl.remove();
    if (wipeEl) wipeEl.remove();
    document.body.classList.remove("locked");
    gsap.set(".mainCanvas", { xPercent: -50, y: 0 });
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

  // Build 12 sparkles
  const sparklesWrap = document.getElementById("intro-sparkles");
  const sparkles = [];
  for (let k = 0; k < 12; k++) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 40 40");
    svg.classList.add("etoile");
    svg.style.left = `${10 + Math.random() * 80}%`;
    svg.style.top = `${10 + Math.random() * 80}%`;
    if (k % 3 === 0) {
      svg.innerHTML = `<path d="M20 0 C22 14 26 18 40 20 C26 22 22 26 20 40 C18 26 14 22 0 20 C14 18 18 14 20 0Z" fill="#1E2A3A"/>`;
    } else {
      svg.innerHTML = `<circle cx="20" cy="20" r="18" fill="none" stroke="#1E2A3A" stroke-width="2.4"/>`;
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
  gsap.set(".arrows", { xPercent: 140 });
  gsap.set(".pillWrap", { xPercent: -50, yPercent: 260 });
  gsap.set(".mainCanvas", { xPercent: -50, y: window.innerHeight });
  gsap.set(banana.group.rotation, { x: 0.3 * Math.PI, y: 2 * Math.PI, z: 0.2 * Math.PI });
  gsap.set(".introG", { xPercent: -100, rotation: -40 });
  gsap.set(".introD", { xPercent: 100, rotation: 40 });

  // 8.1 Intro Timeline
  const rainbowCols = ["c1", "c2", "c3", "c5", "c4", "c6"];
  letters.forEach((lt, i) => {
    const startT = 0.8 + 0.07 * i;
    gsap.to(lt, { scale: 1, duration: 0.6, delay: startT, ease: "elastic.out(2, 0.5)" });
    rainbowCols.forEach((cls, stepIdx) => {
      setTimeout(() => {
        lt.classList.remove(...rainbowCols);
        lt.classList.add(cls);
      }, (startT * 1000) + stepIdx * 70);
    });
    setTimeout(() => {
      lt.classList.remove(...rainbowCols);
      lt.style.color = "#1E2A3A";
    }, (startT * 1000) + rainbowCols.length * 70);
  });

  gsap.to(".sideTags span", {
    autoAlpha: 1,
    y: 0,
    duration: 1.0,
    delay: 1.7,
    stagger: 0.1,
    ease: "elastic.out(0.8, 0.35)",
  });

  sparkles.forEach((sp, k) => {
    gsap.fromTo(
      sp,
      { y: 200, rotation: (Math.random() - 0.5) * 720, scale: 0.5, opacity: 0 },
      {
        y: 0,
        rotation: 0,
        scale: 1 - Math.random() * 0.4,
        opacity: 1,
        duration: 1.5,
        delay: 2.0 + 0.1 * k,
        ease: "elastic.out(0.8, 0.35)",
      }
    );
  });

  gsap.to(wipeCircles, {
    scale: 1,
    duration: 0.55,
    delay: 3.4,
    stagger: 0.035,
    ease: "power3.out",
  });

  // 4.30s Hand-off & 8.2 Hero Entrance
  setTimeout(() => {
    introEl.style.display = "none";
    gsap.to(wipeEl, {
      opacity: 0,
      duration: 0.25,
      onComplete: () => wipeEl.remove(),
    });

    gsap.to(banana.group.rotation, { x: 0, y: 0, z: 0, duration: 1.1, delay: 0.3, ease: "power2.out" });
    gsap.to(".mainCanvas", {
      y: 0,
      duration: 1.1,
      delay: 0.3,
      ease: "elastic.out(1, 0.75)",
      onComplete: () => {
        document.body.classList.remove("locked");
        if (lenis) lenis.start();
        armAutoplay();
      },
    });
    gsap.to([".introG", ".introD"], {
      xPercent: 0,
      rotation: 0,
      duration: 1.2,
      delay: 0.8,
      stagger: 0.1,
      ease: "elastic.out(0.8, 0.75)",
    });
    gsap.to(".header", { yPercent: 0, duration: 0.6, delay: 1.1, ease: "elastic.out(1.1, 0.75)" });
    gsap.to(".arrows", { xPercent: 0, duration: 0.6, delay: 1.1, ease: "elastic.out(1.1, 0.75)" });
    gsap.to(".pillWrap", { yPercent: 0, duration: 0.6, delay: 1.1, ease: "elastic.out(1.1, 0.75)" });
  }, 4300);
}

if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(runEntrance);
} else {
  window.addEventListener("load", runEntrance);
}
