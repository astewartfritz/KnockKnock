/**
 * What the client actually puts on the wire.
 *
 * The API identifies callers by bearer token, never by an id in the body, and
 * these calls used to send both. A body that quietly carries a user_id again
 * would recreate the hole where anyone could act as anyone.
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { setToken, getToken } from "./client";
import { evaluateKnocks, sendKnock, submitFeedback } from "./knocks";
import { updateLocation } from "./location";
import { createEvent, claimOwner, listMyEvents, listEvents } from "./events";
import { verifySignInToken, requestSignInLink } from "./auth";
import { signupTier1 } from "./signup";

function mockFetch(body: unknown = {}) {
  const spy = vi.fn(async () => ({ ok: true, status: 200, statusText: "OK", json: async () => body }));
  vi.stubGlobal("fetch", spy);
  return spy;
}

function sent(spy: ReturnType<typeof mockFetch>) {
  const [url, options] = spy.mock.calls.at(-1) as unknown as [string, RequestInit];
  return {
    url: String(url),
    headers: (options?.headers ?? {}) as Record<string, string>,
    body: options?.body ? JSON.parse(String(options.body)) : undefined,
  };
}

beforeEach(() => {
  setToken("user", null);
  setToken("owner", null);
});

describe("knock calls carry no caller identity", () => {
  it("evaluate sends only a position", async () => {
    const spy = mockFetch({ knocks: [] });
    setToken("user", "u");
    await evaluateKnocks(34.05, -118.25);
    const { body, headers } = sent(spy);
    expect(body).toEqual({ lat: 34.05, lng: -118.25 });
    expect(body).not.toHaveProperty("user_id");
    expect(headers.Authorization).toBe("Bearer u");
  });

  it("send names the event, not the user", async () => {
    const spy = mockFetch({ knock_id: "k" });
    setToken("user", "u");
    await sendKnock("evt-1");
    expect(sent(spy).body).not.toHaveProperty("user_id");
    expect(sent(spy).body.event_id).toBe("evt-1");
  });

  it("feedback names the knock, not the user", async () => {
    const spy = mockFetch({});
    setToken("user", "u");
    await submitFeedback("knock-1", "saved");
    expect(sent(spy).body).toEqual({ knock_id: "knock-1", signal: "saved" });
  });

  it("location update sends only a position", async () => {
    const spy = mockFetch({ knocks: [] });
    setToken("user", "u");
    await updateLocation(1, 2);
    expect(sent(spy).body).toEqual({ lat: 1, lng: 2 });
  });
});

describe("event calls", () => {
  it("create sends no owner_id — the token decides who owns it", async () => {
    const spy = mockFetch({ event_id: "e" });
    setToken("owner", "o");
    await createEvent({ name: "Cafe", geo_fence_points: [[1, 2], [1, 3], [2, 3]] });
    const { body, headers } = sent(spy);
    expect(body).not.toHaveProperty("owner_id");
    expect(headers.Authorization).toBe("Bearer o");
  });

  it("the owner's own listing is authenticated", async () => {
    const spy = mockFetch({ events: [], count: 0 });
    setToken("owner", "o");
    await listMyEvents();
    expect(sent(spy).url).toContain("/api/events/mine");
    expect(sent(spy).headers.Authorization).toBe("Bearer o");
  });

  it("public discovery is not, and cannot be filtered by owner", async () => {
    const spy = mockFetch({ events: [], count: 0 });
    setToken("owner", "o");
    await listEvents("food");
    const { url, headers } = sent(spy);
    expect(url).toContain("/api/events/list");
    expect(url).not.toContain("owner_id");
    expect(headers.Authorization).toBeUndefined();
  });

  it("claiming uses the user token and adopts the owner token it returns", async () => {
    const spy = mockFetch({ owner_id: "joes", token: "new-owner-token", claimed_at: 1 });
    setToken("user", "u");
    await claimOwner("joes");
    // Claiming is an account action, so it authenticates as the user...
    expect(sent(spy).headers.Authorization).toBe("Bearer u");
    // ...and the owner token it hands back becomes the one for owner calls.
    expect(getToken("owner")).toBe("new-owner-token");
  });
});

describe("auth calls", () => {
  it("requesting a link needs no session", async () => {
    const spy = mockFetch({ sent: true, message: "" });
    await requestSignInLink("me@knock.test");
    expect(sent(spy).headers.Authorization).toBeUndefined();
    expect(sent(spy).body).toEqual({ email: "me@knock.test" });
  });

  it("verifying adopts the session it returns", async () => {
    mockFetch({ user_id: "u1", token: "session-token", email: "me@knock.test", email_verified: true });
    await verifySignInToken("magic");
    expect(getToken("user")).toBe("session-token");
  });

  it("signing up adopts its token too", async () => {
    mockFetch({ user_id: "u1", token: "signup-token", tier: "tier_1", message: "" });
    await signupTier1("me@knock.test", "90210");
    expect(getToken("user")).toBe("signup-token");
  });
});
