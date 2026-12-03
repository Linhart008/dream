let csrfToken = null;

export class ApiError extends Error {
  constructor(status, code, message, data) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

export async function refreshCsrfToken() {
  const response = await fetch("/api/auth/csrf", {
    method: "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  });
  const envelope = await parseEnvelope(response);
  csrfToken = envelope.data.csrfToken;
  return csrfToken;
}

export async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  const request = { method, headers, credentials: "same-origin", signal: options.signal };

  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    request.body = JSON.stringify(options.body);
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    if (!csrfToken) await refreshCsrfToken();
    headers.set("X-CSRF-Token", csrfToken);
  }

  let response;
  try {
    response = await fetch(path, request);
  } catch (_error) {
    throw new ApiError(0, "NETWORK_ERROR", "网络连接失败，请检查连接后重试", null);
  }
  const envelope = await parseEnvelope(response);
  if (response.status === 401 && envelope.code === "AUTH_REQUIRED") {
    csrfToken = null;
    window.dispatchEvent(new CustomEvent("star-dream:unauthorized"));
  }
  if (!response.ok) {
    throw new ApiError(response.status, envelope.code, envelope.message, envelope.data);
  }
  if (path === "/api/auth/logout") csrfToken = null;
  return envelope.data;
}

async function parseEnvelope(response) {
  let envelope;
  try {
    envelope = await response.json();
  } catch (_error) {
    throw new ApiError(response.status, "INVALID_RESPONSE", "服务暂时不可用，请稍后重试", null);
  }
  if (!envelope || typeof envelope.code !== "string" || typeof envelope.message !== "string") {
    throw new ApiError(response.status, "INVALID_RESPONSE", "服务暂时不可用，请稍后重试", null);
  }
  return envelope;
}
