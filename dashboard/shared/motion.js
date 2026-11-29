/**
 * Calm Spring Helpers for Dashboard Pages (/app.html)
 * Uses GSAP springs when available and respects prefers-reduced-motion.
 */

export const REDUCED_MOTION = () =>
  window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function animateHeaderEnter(headerEl) {
  if (!headerEl || REDUCED_MOTION() || !window.gsap) return;
  window.gsap.fromTo(
    headerEl,
    { yPercent: -100 },
    { yPercent: 0, duration: 0.6, ease: "elastic.out(1.1, 0.75)", clearProps: "transform" }
  );
}

export function animateCardsEnter(containerEl) {
  if (!containerEl || REDUCED_MOTION() || !window.gsap) return;
  const cards = containerEl.querySelectorAll(".dash-card");
  if (!cards.length) return;
  window.gsap.fromTo(
    cards,
    { y: 24, autoAlpha: 0 },
    {
      y: 0,
      autoAlpha: 1,
      duration: 0.6,
      ease: "elastic.out(1, 0.75)",
      stagger: 0.06,
      clearProps: "transform,opacity,visibility",
    }
  );
}

export function animateRankReorder(listEl, renderFn) {
  if (!listEl || REDUCED_MOTION() || !window.gsap) {
    renderFn();
    return;
  }
  const prevBoxes = new Map();
  listEl.querySelectorAll("[data-batch-id]").forEach((el) => {
    prevBoxes.set(el.getAttribute("data-batch-id"), el.getBoundingClientRect().top);
  });

  renderFn();

  listEl.querySelectorAll("[data-batch-id]").forEach((el) => {
    const id = el.getAttribute("data-batch-id");
    const oldTop = prevBoxes.get(id);
    if (oldTop === undefined) return;
    const dy = oldTop - el.getBoundingClientRect().top;
    if (Math.abs(dy) > 2) {
      window.gsap.fromTo(
        el,
        { y: dy },
        { y: 0, duration: 0.8, ease: "elastic.out(0.8, 0.5)", clearProps: "transform" }
      );
    }
  });
}
