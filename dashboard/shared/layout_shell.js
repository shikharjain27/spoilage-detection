/**
 * Centralized Client-Side Layout Shell Helpers — SellFirst
 *
 * Exports the canonical typographic brand pill definition (`BRAND_NAME`,
 * `BRAND_WORDMARK_HTML`, `renderBrandPill`) and delegated `[data-nav]` routing
 * for the authenticated `/app` shell so individual view renderers declare
 * navigation targets rather than wiring ad-hoc `navigate()` click handlers.
 */

export const BRAND_NAME = "SellFirst";
export const BRAND_WORDMARK_HTML = 'Sell<em class="wordmark-accent">First</em>';

export function renderBrandPill({
  href = "/",
  ariaLabel = `${BRAND_NAME} Home`,
  extraClasses = "",
  navRoute = null,
} = {}) {
  const cls = `brand-lockup ${extraClasses}`.trim();
  const navAttr = navRoute ? ` data-nav="${navRoute}"` : "";
  return `
    <a href="${href}" class="${cls}"${navAttr} aria-label="${ariaLabel}">
      <span class="wordmark">${BRAND_WORDMARK_HTML}</span>
    </a>
  `.trim();
}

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
