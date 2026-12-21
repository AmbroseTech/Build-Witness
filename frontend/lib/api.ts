export const API_BASE =
  typeof window === "undefined"
    ? process.env.INTERNAL_BACKEND_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
    : "";

const TOKEN_STORAGE_KEY = "bw_session_token";
const WORKSPACE_STORAGE_KEY = "bw_active_workspace_id";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function getStoredWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(WORKSPACE_STORAGE_KEY);
}

export function setStoredWorkspaceId(id: string | null) {
  if (typeof window === "undefined") return;
  if (id) window.localStorage.setItem(WORKSPACE_STORAGE_KEY, id);
  else window.localStorage.removeItem(WORKSPACE_STORAGE_KEY);
}

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit & { token?: string | null } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const authToken = token !== undefined ? token : getStoredToken();
  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;

  const mergedHeaders: Record<string, string> = {
    ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(headers as Record<string, string> | undefined),
  };
  if (authToken) {
    mergedHeaders["Authorization"] = `Bearer ${authToken}`;
  }

  const res = await fetch(url, {
    ...rest,
    headers: mergedHeaders,
    credentials: "include",
  });

  if (!res.ok) {
    let payload: any = null;
    try {
      payload = await res.json();
    } catch {
      payload = { detail: res.statusText };
    }
    const msg =
      typeof payload?.detail === "string"
        ? payload.detail
        : payload?.detail?.message || payload?.error || `Request failed (${res.status})`;
    throw new ApiError(res.status, msg, payload?.detail);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}
