import { useAppStore } from "@/stores/useAppStore";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** Turn FastAPI error details (string, validation list, or {message, missing}) into readable text. */
export function describeDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg) : String(d)))
      .join("; ");
  }
  if (detail && typeof detail === "object") {
    const o = detail as { message?: unknown; missing?: Array<{ label?: string; detail?: string | null }> };
    const missing = Array.isArray(o.missing)
      ? o.missing.map((m) => (m.detail ? `${m.label}: ${m.detail}` : m.label)).filter(Boolean).join("; ")
      : "";
    return [o.message ? String(o.message) : "", missing ? `Missing: ${missing}` : ""].filter(Boolean).join(" ") || JSON.stringify(detail);
  }
  return String(detail);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = useAppStore.getState().token;
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      typeof data === "object" && data !== null && "detail" in data
        ? describeDetail((data as { detail: unknown }).detail)
        : `Request failed (${response.status})`;
    if (response.status === 401) {
      useAppStore.getState().logout();
    }
    throw new ApiError(response.status, detail);
  }

  return data as T;
}

export async function downloadProtectedFile(
  path: string,
  filename: string
): Promise<void> {
  const token = useAppStore.getState().token;
  const resp = await fetch(`${API_BASE_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!resp.ok) {
    throw new ApiError(resp.status, "Failed to download file");
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
