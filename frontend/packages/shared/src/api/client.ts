const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string
  ) {
    super(`API ${status}: ${detail}`);
    this.name = "ApiError";
  }
}

/**
 * Bearer tokens for the two subject kinds the API issues. Held in module
 * state and mirrored to localStorage so a reload keeps the session.
 */
export type TokenKind = "user" | "owner";

const STORAGE_KEYS: Record<TokenKind, string> = {
  user: "knock_user_token",
  owner: "knock_owner_token",
};

const tokens: Record<TokenKind, string | null> = { user: null, owner: null };

export function setToken(kind: TokenKind, token: string | null): void {
  tokens[kind] = token;
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem(STORAGE_KEYS[kind], token);
  } else {
    localStorage.removeItem(STORAGE_KEYS[kind]);
  }
}

export function getToken(kind: TokenKind): string | null {
  if (tokens[kind]) return tokens[kind];
  if (typeof window === "undefined") return null;
  tokens[kind] = localStorage.getItem(STORAGE_KEYS[kind]);
  return tokens[kind];
}

function headers(kind?: TokenKind): Record<string, string> {
  const base: Record<string, string> = { "Content-Type": "application/json" };
  if (!kind) return base;
  const token = getToken(kind);
  if (token) base.Authorization = `Bearer ${token}`;
  return base;
}

async function handleResponse<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const body = await resp.json();
      detail = body.detail || body.message || detail;
    } catch {}
    throw new ApiError(resp.status, detail);
  }
  return resp.json();
}

export async function apiGet<T>(
  path: string,
  params?: Record<string, string | number>,
  auth?: TokenKind
): Promise<T> {
  const url = new URL(`${BASE_URL}${path}`);
  if (params) {
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, String(v)));
  }
  const resp = await fetch(url.toString(), { headers: headers(auth) });
  return handleResponse<T>(resp);
}

export async function apiPost<T>(path: string, body?: unknown, auth?: TokenKind): Promise<T> {
  const resp = await fetch(new URL(`${BASE_URL}${path}`).toString(), {
    method: "POST",
    headers: headers(auth),
    body: body ? JSON.stringify(body) : undefined,
  });
  return handleResponse<T>(resp);
}

export async function apiPatch<T>(path: string, body?: unknown, auth?: TokenKind): Promise<T> {
  const resp = await fetch(new URL(`${BASE_URL}${path}`).toString(), {
    method: "PATCH",
    headers: headers(auth),
    body: body ? JSON.stringify(body) : undefined,
  });
  return handleResponse<T>(resp);
}
