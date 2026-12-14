const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";
const TOKEN_KEY = "cmanagev_access_token";

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export function getStoredToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function extractErrorMessage(payload, fallback) {
  if (!payload) return fallback;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    return payload.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  if (typeof payload.message === "string") return payload.message;
  return fallback;
}

async function request(path, { method = "GET", body, params, auth = true } = {}) {
  const url = new URL(`${API_BASE}${path}`, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && String(value).trim() !== "") {
        url.searchParams.set(key, String(value));
      }
    });
  }

  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const token = getStoredToken();
  if (auth && token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const targetUrl = API_BASE.startsWith("http")
    ? url.toString()
    : url.pathname + url.search;

  const response = await fetch(targetUrl, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (response.status === 401 && auth && unauthorizedHandler) {
    unauthorizedHandler("Your session has expired. Please sign in again.");
  }

  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let payload = null;
    if (contentType.includes("application/json")) {
      payload = await response.json().catch(() => null);
    }
    const msg = extractErrorMessage(payload, `Request failed with status ${response.status}`);
    throw new ApiError(msg, response.status, payload);
  }

  if (contentType.includes("application/json")) {
    return response.json();
  }
  return response;
}

export const authApi = {
  register({ name, email, password, invite_code }) {
    const payload = { name, email, password };
    if (invite_code && invite_code.trim()) {
      payload.invite_code = invite_code.trim();
    }
    return request("/auth/register", {
      method: "POST",
      body: payload,
      auth: false,
    });
  },

  login({ email, password }) {
    return request("/auth/login", {
      method: "POST",
      body: { email, password },
      auth: false,
    });
  },

  logout() {
    return request("/auth/logout", {
      method: "POST",
    });
  },

  me() {
    return request("/auth/me", {
      method: "GET",
    });
  },
};

export const contactsApi = {
  list({ category, search, field } = {}) {
    return request("/contacts", {
      method: "GET",
      params: { category, search, field },
    });
  },

  summary() {
    return request("/contacts/summary", {
      method: "GET",
    });
  },

  getById(contactId) {
    return request(`/contacts/${encodeURIComponent(contactId)}`, {
      method: "GET",
    });
  },

  create(contactData) {
    return request("/contacts", {
      method: "POST",
      body: contactData,
    });
  },

  update(contactId, updates) {
    return request(`/contacts/${encodeURIComponent(contactId)}`, {
      method: "PUT",
      body: updates,
    });
  },

  remove(contactId) {
    return request(`/contacts/${encodeURIComponent(contactId)}`, {
      method: "DELETE",
    });
  },

  async exportCsv() {
    const token = getStoredToken();
    const response = await fetch(`${API_BASE}/contacts/export`, {
      method: "GET",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });

    if (response.status === 401 && unauthorizedHandler) {
      unauthorizedHandler("Your session has expired. Please sign in again.");
    }

    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      throw new ApiError(
        extractErrorMessage(payload, `Export failed (${response.status})`),
        response.status,
        payload
      );
    }

    const blob = await response.blob();
    const objectUrl = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = "contacts_export.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(objectUrl);
  },
};
