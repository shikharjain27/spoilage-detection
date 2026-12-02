/**
 * Vendor Login & Registration Controller (/login)
 * Preserves all /api/v1/auth/* endpoints, field IDs, error messages, and /app redirects.
 */

const tabSignIn = document.getElementById("tab-signin");
const tabRegister = document.getElementById("tab-register");
const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const errBox = document.getElementById("auth-error");

const stepTag = document.getElementById("auth-step-tag");
const cardTitle = document.getElementById("auth-card-title");
const cardDesc = document.getElementById("auth-card-desc");
const editorialTitle = document.getElementById("auth-editorial-title");
const editorialSub = document.getElementById("auth-editorial-sub");
const ghostWord = document.getElementById("auth-ghost-word");

const loginSubmitBtn = document.getElementById("btn-login-submit");
const registerSubmitBtn = document.getElementById("btn-register-submit");
const copyTokenBtn = document.getElementById("btn-copy-token");

function showErr(msg) {
  if (!msg) {
    errBox.classList.add("hidden");
    errBox.textContent = "";
  } else {
    errBox.classList.remove("hidden");
    errBox.textContent = msg;
  }
}

function setSubmitting(btn, isBusy, busyText, idleText) {
  if (!btn) return;
  btn.disabled = isBusy;
  const lbl = btn.querySelector(".btn-label");
  if (lbl) lbl.textContent = isBusy ? busyText : idleText;
}

function triggerFormSwap(formEl) {
  if (!formEl) return;
  formEl.classList.remove("is-swapping");
  void formEl.offsetWidth;
  formEl.classList.add("is-swapping");
}

function activateMode(mode, animate = true) {
  showErr(null);
  const isRegister = mode === "register";

  tabSignIn.classList.toggle("is-active", !isRegister);
  tabSignIn.setAttribute("aria-selected", String(!isRegister));
  tabRegister.classList.toggle("is-active", isRegister);
  tabRegister.setAttribute("aria-selected", String(isRegister));

  if (isRegister) {
    loginForm.classList.add("hidden");
    registerForm.classList.remove("hidden");
    document.getElementById("token-reveal")?.classList.add("hidden");
    if (animate) triggerFormSwap(registerForm);
    if (stepTag) stepTag.textContent = "02 / ONBOARDING";
    if (cardTitle) cardTitle.textContent = "Create vendor workspace";
    if (cardDesc) cardDesc.textContent = "Set up your isolated storage room and receive a hardware pairing token.";
    if (editorialTitle) {
      editorialTitle.innerHTML = `<span class="auth-title-line">Set up your</span><span class="auth-title-line">storage <em>workspace.</em></span>`;
    }
    if (editorialSub) {
      editorialSub.textContent = "Register once to track crates, configure email spoilage alerts, and pair edge cameras in seconds.";
    }
    if (ghostWord) ghostWord.textContent = "ONBOARD";
  } else {
    registerForm.classList.add("hidden");
    document.getElementById("token-reveal")?.classList.add("hidden");
    loginForm.classList.remove("hidden");
    if (animate) triggerFormSwap(loginForm);
    if (stepTag) stepTag.textContent = "01 / AUTHENTICATE";
    if (cardTitle) cardTitle.textContent = "Sign in to your storage";
    if (cardDesc) cardDesc.textContent = "Enter your workspace email and password to open the live ranking board.";
    if (editorialTitle) {
      editorialTitle.innerHTML = `<span class="auth-title-line">Your cold room,</span><span class="auth-title-line">ranked <em>every</em> morning.</span>`;
    }
    if (editorialSub) {
      editorialSub.textContent = "Sign in to view live batch urgency, 7-day ripening trajectories, and pair edge cameras with your storage crates.";
    }
    if (ghostWord) ghostWord.textContent = "STORAGE";
  }
}

tabSignIn.addEventListener("click", () => activateMode("signin"));
tabRegister.addEventListener("click", () => activateMode("register"));

// Support ?mode=register deep link if opened directly
if (new URLSearchParams(window.location.search).get("mode") === "register") {
  activateMode("register", false);
}

// Accessible password visibility toggles
document.querySelectorAll("[data-toggle-pwd]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const input = document.getElementById(btn.getAttribute("data-toggle-pwd"));
    if (!input) return;
    const isHidden = input.type === "password";
    input.type = isHidden ? "text" : "password";
    btn.setAttribute("aria-pressed", String(isHidden));
    btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
  });
});

// Copy one-time device pairing token
if (copyTokenBtn) {
  copyTokenBtn.addEventListener("click", async () => {
    const code = document.getElementById("new-device-token")?.textContent?.trim();
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code);
      copyTokenBtn.textContent = "Copied";
      setTimeout(() => {
        copyTokenBtn.textContent = "Copy";
      }, 1800);
    } catch (_) {
      copyTokenBtn.textContent = "Select & Copy";
    }
  });
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showErr(null);
  setSubmitting(loginSubmitBtn, true, "Signing in…", "Sign In to Live Dashboard");
  try {
    const res = await fetch("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.getElementById("login-email").value,
        password: document.getElementById("login-password").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Login failed");
    window.location.href = "/app";
  } catch (err) {
    showErr(err.message);
    setSubmitting(loginSubmitBtn, false, "Signing in…", "Sign In to Live Dashboard");
  }
});

registerForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showErr(null);
  setSubmitting(registerSubmitBtn, true, "Creating workspace…", "Create Vendor Workspace");
  try {
    const res = await fetch("/api/v1/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        business_name: document.getElementById("reg-business").value,
        email: document.getElementById("reg-email").value,
        password: document.getElementById("reg-password").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Registration failed");
    registerForm.classList.add("hidden");
    document.getElementById("new-device-token").textContent = data.device_token;
    document.getElementById("token-reveal").classList.remove("hidden");
    if (stepTag) stepTag.textContent = "03 / READY";
    if (cardTitle) cardTitle.textContent = "Workspace created";
    if (cardDesc) cardDesc.textContent = "Save your hardware pairing token below, then open your live dashboard.";
  } catch (err) {
    showErr(err.message);
  } finally {
    setSubmitting(registerSubmitBtn, false, "Creating workspace…", "Create Vendor Workspace");
  }
});

// Redirect immediately if already authenticated
fetch("/api/v1/auth/me").then((r) => {
  if (r.ok) window.location.href = "/app";
});
