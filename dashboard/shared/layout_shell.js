/**
 * Centralized Client-Side Layout Shell Helpers — SELL-FIRST
 *
 * Provides delegated `[data-nav]` routing for the authenticated `/app` shell so
 * individual view renderers declare navigation targets rather than wiring ad-hoc
 * `navigate()` click handlers per button.
 */

export function syncActiveNav(currentRoute) {
  document.querySelectorAll(".nav-item[data-route]").forEach((btn) => {
    const target = btn.getAttribute("data-route");
    const isActive = currentRoute === target || (currentRoute === "/batch" && target === "/");
    btn.classList.toggle("active", isActive);
    if (isActive) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

export function initAppNavigation({ onNavigate, onBeforeNavigate } = {}) {
  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-nav]");
    if (!trigger) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    const targetRoute = trigger.getAttribute("data-nav");
    if (!targetRoute || !targetRoute.startsWith("/")) return;

    event.preventDefault();
    if (typeof onBeforeNavigate === "function") {
      onBeforeNavigate(trigger, targetRoute);
    }
    if (typeof onNavigate === "function") {
      onNavigate(targetRoute);
    }
  });
}
