// frontend/src/api.js
const API_ROOT = import.meta.env.VITE_API_ROOT || "http://127.0.0.1:8000";

async function req(path, opts = {}) {
  const url = API_ROOT + path;
  const fetchOpts = Object.assign(
    { credentials: "same-origin", headers: {} },
    opts
  );

  // ensure JSON header for bodies
  if (fetchOpts.body && !fetchOpts.headers["Content-Type"]) {
    fetchOpts.headers["Content-Type"] = "application/json";
  }

  const res = await fetch(url, fetchOpts);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    const err = new Error(`Request failed ${res.status}: ${text || res.statusText}`);
    err.status = res.status;
    err.body = text;
    throw err;
  }
  // some endpoints return plain text; try parse JSON safely
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return res.json();
  }
  return res.text();
}

export default {
  // basic endpoints
  snapshot: () => req("/api/snapshot"),
  generate: (p) =>
    req("/api/generate-synthetic", {
      method: "POST",
      body: JSON.stringify(p),
    }),

  // AI flow
  suggest: (payload) =>
    req("/api/suggest", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  preview: (action) =>
    req("/api/preview-action", {
      method: "POST",
      body: JSON.stringify(action),
    }),
  apply: (action) =>
    req("/api/apply-action", {
      method: "POST",
      body: JSON.stringify(action),
    }),

  // audit
  audit: (lines = 200) => req(`/api/audit?lines=${encodeURIComponent(lines)}`),
};