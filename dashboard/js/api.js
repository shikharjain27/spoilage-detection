/**
 * Authenticated Core Product API Adapter (/app)
 * Talks strictly to /api/v1/* backed by data/spoilage.db (zero mock fallback).
 */

window.API = {
  async _fetchJson(url, options = {}) {
    const res = await fetch(url, { credentials: "same-origin", ...options });
    if (res.status === 401) {
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail || `HTTP ${res.status} on ${url}`);
    }
    return res.json();
  },

  async getMe() {
    return this._fetchJson("/api/v1/auth/me");
  },

  async logout() {
    await fetch("/api/v1/auth/logout", { method: "POST", credentials: "same-origin" });
    window.location.href = "/login";
  },

  async getMeta() {
    try {
      return await this._fetchJson("/api/v1/meta");
    } catch (_) {
      return { mode: "live", last_updated: null, offline: true };
    }
  },

  async getRanking(status = "active") {
    try {
      return await this._fetchJson(`/api/v1/ranking?status=${encodeURIComponent(status)}`);
    } catch (_) {
      return [];
    }
  },

  async getBatchDetail(batchId) {
    try {
      return await this._fetchJson(`/api/v1/batches/${encodeURIComponent(batchId)}`);
    } catch (_) {
      return null;
    }
  },

  async getAmbient() {
    try {
      return await this._fetchJson("/api/v1/ambient");
    } catch (_) {
      return { temp_c: null, pressure_hpa: null, air_quality: "Normal", is_stale: false };
    }
  },

  async getAlerts() {
    try {
      return await this._fetchJson("/api/v1/alerts");
    } catch (_) {
      return [];
    }
  },

  async createBatch(payload) {
    return this._fetchJson("/api/v1/batches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id: payload.batch_id || undefined,
        name: payload.name,
        initial_weight_g: Number(payload.initial_weight_g),
      }),
    });
  },

  async markSold(batchId) {
    return this._fetchJson(`/api/v1/batches/${encodeURIComponent(batchId)}/sold`, {
      method: "POST",
    });
  },

  async deleteBatch(batchId) {
    return this._fetchJson(`/api/v1/batches/${encodeURIComponent(batchId)}`, {
      method: "DELETE",
    });
  },

  async getNotificationSettings() {
    return this._fetchJson("/api/v1/settings/notifications");
  },

  async updateNotificationSettings(payload) {
    return this._fetchJson("/api/v1/settings/notifications", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  async rotateDeviceToken() {
    return this._fetchJson("/api/v1/settings/device-token/rotate", {
      method: "POST",
    });
  },
};
