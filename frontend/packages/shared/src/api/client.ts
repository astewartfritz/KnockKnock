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

export async function apiGet<T>(path: string, params?: Record<string, string | number>): Promise<T> {
  const url = new URL(`${BASE_URL}${path}`);
  if (params) {
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, String(v)));
  }
  const resp = await fetch(url.toString(), {
    credentials: "include",
    headers: { "Content-Type": "application/json" },
  });
  return handleResponse<T>(resp);
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const url = new URL(`${BASE_URL}${path}`);
  const resp = await fetch(url.toString(), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  return handleResponse<T>(resp);
}

export async function apiPatch<T>(path: string, body?: unknown): Promise<T> {
  const url = new URL(`${BASE_URL}${path}`);
  const resp = await fetch(url.toString(), {
    method: "PATCH",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  return handleResponse<T>(resp);
}
