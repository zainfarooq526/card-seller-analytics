import type { Dashboard, Forecast, ImportResult, Item, Mapping, Preview, User } from "./types";

// The GitHub Pages demo has no backend. It reads JSON files that scripts/export_demo.py
// saved from the real API, so the numbers are what the API returns for the sample data.
export const DEMO = import.meta.env.VITE_DEMO === "1";

let csrfToken = "";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.method && init.method !== "GET") headers.set("X-CSRF-Token", csrfToken);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const res = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiError(res.status, typeof detail === "string" ? detail : `Request failed (${res.status})`);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

function demoFile<T>(name: string): Promise<T> {
  return fetch(`${import.meta.env.BASE_URL}demo/${name}.json`).then((r) => r.json());
}

function remember(user: User): User {
  csrfToken = user.csrf_token;
  return user;
}

const readOnly = () => Promise.reject(new ApiError(403, "This is a read-only demo. Run the app locally to try this."));

export const api = {
  me: () => (DEMO ? demoFile<User>("me") : request<User>("/api/auth/me").then(remember)),
  login: (email: string, password: string) =>
    request<User>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }).then(remember),
  register: (email: string, password: string) =>
    request<User>("/api/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }).then(remember),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),

  dashboard: (days: number | null, lastSale: string | null) => {
    if (DEMO) return demoFile<Dashboard>(`dashboard-${days ?? "all"}`);
    if (!days || !lastSale) return request<Dashboard>("/api/dashboard");
    const end = new Date(lastSale + "T00:00:00Z");
    const start = new Date(end.getTime() - (days - 1) * 86_400_000);
    return request<Dashboard>(`/api/dashboard?start=${start.toISOString().slice(0, 10)}&end=${lastSale}`);
  },
  forecast: () => (DEMO ? demoFile<Forecast>("forecast") : request<Forecast>("/api/forecast")),
  summary: () =>
    DEMO
      ? demoFile<{ bullets: string[]; source: string }>("summary")
      : request<{ bullets: string[]; source: string }>("/api/ai/weekly-summary"),

  items: (q: string) =>
    DEMO
      ? demoFile<{ total: number; items: Item[] }>("items").then((data) => {
          const items = data.items.filter((i) => (i.title + i.category).toLowerCase().includes(q.toLowerCase()));
          return q ? { total: items.length, items } : data;
        })
      : request<{ total: number; items: Item[] }>(`/api/items?limit=100&q=${encodeURIComponent(q)}`),
  updateItem: (id: number, body: { cost_basis?: string; category?: string; clear_cost_basis?: boolean }) =>
    DEMO ? readOnly() : request<Item>(`/api/items/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  listing: (itemId: number) =>
    DEMO
      ? readOnly()
      : request<{ title: string; description: string; source: string }>("/api/ai/listing", {
          method: "POST",
          body: JSON.stringify({ item_id: itemId }),
        }),

  preview: (file: File) => {
    if (DEMO) return readOnly();
    const form = new FormData();
    form.append("file", file);
    return request<Preview>("/api/imports/preview", { method: "POST", body: form });
  },
  runImport: (file: File, mapping: Mapping) => {
    const form = new FormData();
    form.append("file", file);
    form.append("mapping", JSON.stringify(mapping));
    return request<ImportResult>("/api/imports", { method: "POST", body: form });
  },
};
