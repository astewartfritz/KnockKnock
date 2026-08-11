import { describe, it, expect, vi, beforeEach } from "vitest";
import { apiGet, apiPost, apiPatch, setToken, getToken, ApiError } from "./client";

const BASE = "http://localhost:8000";

function mockFetch(body: unknown = {}, init: { ok?: boolean; status?: number } = {}) {
  const spy = vi.fn(async () => ({
    ok: init.ok ?? true,
    status: init.status ?? 200,
    statusText: "OK",
    json: async () => body,
  }));
  vi.stubGlobal("fetch", spy);
  return spy;
}

function lastCall(spy: ReturnType<typeof mockFetch>) {
  const [url, options] = spy.mock.calls.at(-1) as unknown as [string, RequestInit];
  return { url, options, headers: (options?.headers ?? {}) as Record<string, string> };
}

beforeEach(() => {
  // Module state persists between tests; the browser wouldn't carry a token
  // across a sign-out, and neither should the suite.
  setToken("user", null);
  setToken("owner", null);
});

describe("token store", () => {
  it("keeps user and owner tokens apart", () => {
    setToken("user", "u-token");
    setToken("owner", "o-token");
    expect(getToken("user")).toBe("u-token");
    expect(getToken("owner")).toBe("o-token");
  });

  it("survives a reload by reading localStorage", () => {
    localStorage.setItem("knock_user_token", "from-storage");
    // Simulates a fresh page load, where module state starts empty.
    setToken("user", null);
    localStorage.setItem("knock_user_token", "from-storage");
    expect(getToken("user")).toBe("from-storage");
  });

  it("clearing a token removes it from storage too", () => {
    setToken("user", "u-token");
    setToken("user", null);
    expect(getToken("user")).toBeNull();
    expect(localStorage.getItem("knock_user_token")).toBeNull();
  });

  it("clearing one kind leaves the other alone", () => {
    setToken("user", "u-token");
    setToken("owner", "o-token");
    setToken("user", null);
    expect(getToken("user")).toBeNull();
    expect(getToken("owner")).toBe("o-token");
  });
});

describe("authorization headers", () => {
  it("sends no Authorization header on public calls", async () => {
    const spy = mockFetch();
    setToken("user", "u-token");
    await apiGet("/api/events/list");
    expect(lastCall(spy).headers.Authorization).toBeUndefined();
  });

  it("attaches the user token when a user call asks for it", async () => {
    const spy = mockFetch();
    setToken("user", "u-token");
    await apiGet("/api/auth/me", undefined, "user");
    expect(lastCall(spy).headers.Authorization).toBe("Bearer u-token");
  });

  it("attaches the owner token for owner calls, never the user one", async () => {
    const spy = mockFetch();
    setToken("user", "u-token");
    setToken("owner", "o-token");
    await apiGet("/api/events/mine", undefined, "owner");
    expect(lastCall(spy).headers.Authorization).toBe("Bearer o-token");
  });

  it("omits the header when the requested kind is missing", async () => {
    const spy = mockFetch();
    setToken("user", "u-token");
    await apiPost("/api/events/create", { name: "x" }, "owner");
    expect(lastCall(spy).headers.Authorization).toBeUndefined();
  });
});

describe("requests", () => {
  it("serializes a JSON body on POST", async () => {
    const spy = mockFetch();
    await apiPost("/api/auth/verify", { token: "abc" });
    const { options } = lastCall(spy);
    expect(options.method).toBe("POST");
    expect(options.body).toBe(JSON.stringify({ token: "abc" }));
  });

  it("sends no body when there is nothing to send", async () => {
    const spy = mockFetch();
    await apiPost("/api/events/x/deactivate", undefined, "owner");
    expect(lastCall(spy).options.body).toBeUndefined();
  });

  it("uses PATCH where the API expects it", async () => {
    const spy = mockFetch();
    await apiPatch("/api/signup/profile/u1/slider", { serendipity_slider: 0.5 }, "user");
    expect(lastCall(spy).options.method).toBe("PATCH");
  });

  it("puts query parameters on the URL", async () => {
    const spy = mockFetch();
    await apiGet("/api/events/list", { category: "food", limit: 5 });
    expect(lastCall(spy).url).toBe(`${BASE}/api/events/list?category=food&limit=5`);
  });
});

describe("errors", () => {
  it("raises ApiError carrying the server's detail", async () => {
    mockFetch({ detail: "That business name is already claimed" }, { ok: false, status: 409 });
    await expect(apiPost("/api/events/claim", { owner_id: "x" }, "user")).rejects.toMatchObject({
      status: 409,
      detail: "That business name is already claimed",
    });
  });

  it("falls back to the status text when the body isn't JSON", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({
      ok: false,
      status: 500,
      statusText: "Internal Server Error",
      json: async () => {
        throw new Error("not json");
      },
    })));
    await expect(apiGet("/api/health")).rejects.toBeInstanceOf(ApiError);
  });
});
