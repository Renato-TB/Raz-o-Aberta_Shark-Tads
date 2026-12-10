const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message, code = "API_ERROR", status = 400, details = {}) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

async function request(method, path, body = null) {
  const headers = { "Content-Type": "application/json" };
  const token = localStorage.getItem("razao_token");
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const options = { method, headers };
  if (body !== null) {
    options.body = JSON.stringify(body);
  }

  const res = await fetch(`${API_BASE}${path}`, options);
  const warningSimulados = res.headers.get("x-warning-dados-simulados") === "true";

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();

  if (!res.ok) {
    const msg =
      (data && (data.message || data.detail)) ||
      `Erro na requisição (${res.status})`;
    throw new ApiError(msg, data?.code || "HTTP_ERROR", res.status, data?.details || {});
  }

  if (data && typeof data === "object" && warningSimulados) {
    data._headerWarningDadosSimulados = true;
  }
  return data;
}

export const api = {
  get: (path) => request("GET", path),
  post: (path, body) => request("POST", path, body),
  patch: (path, body) => request("PATCH", path, body),
};
