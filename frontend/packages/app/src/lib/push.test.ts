/**
 * Push enablement.
 *
 * pushManager.subscribe() does not reject when the browser cannot reach its
 * push service — it hangs, which left the toggle spinning forever. The
 * timeout below is the regression test for that.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { setToken } from "@knock/shared";
import { enablePush, pushSupported, disablePush } from "./push";

const VAPID = "BFakePublicKeyValue_-abc123";

function stubServiceWorker(subscribeImpl: () => Promise<unknown>) {
  // Loosely typed so individual tests can swap getSubscription for one that
  // returns an existing subscription.
  const registration: any = {
    pushManager: {
      getSubscription: vi.fn(async (): Promise<any> => null),
      subscribe: vi.fn(subscribeImpl),
    },
  };
  vi.stubGlobal("navigator", {
    serviceWorker: {
      register: vi.fn(async () => registration),
      getRegistration: vi.fn(async () => registration),
      ready: Promise.resolve(registration),
    },
  });
  vi.stubGlobal("PushManager", function () {});
  vi.stubGlobal("Notification", { permission: "granted", requestPermission: vi.fn(async () => "granted") });
  return registration;
}

function stubKeyEndpoint(available = true) {
  vi.stubGlobal("fetch", vi.fn(async () => ({
    ok: true,
    status: 200,
    statusText: "OK",
    json: async () => ({ public_key: available ? VAPID : "", available, reason: available ? "" : "not configured" }),
  })));
}

beforeEach(() => {
  setToken("user", "u-token");
  vi.useRealTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("capability detection", () => {
  it("reports unsupported when the browser lacks the APIs", () => {
    vi.stubGlobal("navigator", {});
    expect(pushSupported()).toBe(false);
  });

  it("refuses to enable on an unsupported browser", async () => {
    vi.stubGlobal("navigator", {});
    expect(await enablePush()).toEqual({ status: "unsupported" });
  });
});

describe("enablePush", () => {
  it("reports unconfigured when the server has no VAPID keys", async () => {
    stubServiceWorker(async () => ({}));
    stubKeyEndpoint(false);
    const result = await enablePush();
    expect(result.status).toBe("unconfigured");
    expect(result.detail).toContain("not configured");
  });

  it("reports denied when the user refuses the permission", async () => {
    stubServiceWorker(async () => ({}));
    stubKeyEndpoint();
    vi.stubGlobal("Notification", {
      permission: "default",
      requestPermission: vi.fn(async () => "denied"),
    });
    expect((await enablePush()).status).toBe("denied");
  });

  it("subscribes and registers with the server when everything is available", async () => {
    const subscription = {
      endpoint: "https://push.example/x",
      toJSON: () => ({ endpoint: "https://push.example/x", keys: { p256dh: "a", auth: "b" } }),
    };
    const registration = stubServiceWorker(async () => subscription);

    const calls: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      calls.push(String(url));
      return {
        ok: true, status: 200, statusText: "OK",
        json: async () => ({ public_key: VAPID, available: true, reason: "" }),
      };
    }));

    expect((await enablePush()).status).toBe("ready");
    expect(registration.pushManager.subscribe).toHaveBeenCalled();
    expect(calls.some((u) => u.includes("/api/push/subscribe"))).toBe(true);
  });

  it("gives up rather than hanging when the push service is unreachable", async () => {
    // The real failure: a promise that never settles.
    stubServiceWorker(() => new Promise(() => {}));
    stubKeyEndpoint();

    vi.useFakeTimers();
    const pending = enablePush();
    await vi.advanceTimersByTimeAsync(20000);
    const result = await pending;

    expect(result.status).toBe("unreachable");
    expect(result.detail).toMatch(/push service/i);
  });

  it("reuses an existing subscription instead of making another", async () => {
    const existing = {
      endpoint: "https://push.example/existing",
      toJSON: () => ({ endpoint: "https://push.example/existing", keys: { p256dh: "a", auth: "b" } }),
    };
    const registration = stubServiceWorker(async () => ({}));
    registration.pushManager.getSubscription = vi.fn(async () => existing);
    stubKeyEndpoint();

    expect((await enablePush()).status).toBe("ready");
    expect(registration.pushManager.subscribe).not.toHaveBeenCalled();
  });
});

describe("disablePush", () => {
  it("tells the server before dropping it locally", async () => {
    const order: string[] = [];
    const subscription = {
      endpoint: "https://push.example/x",
      unsubscribe: vi.fn(async () => {
        order.push("browser");
        return true;
      }),
    };
    const registration = stubServiceWorker(async () => ({}));
    registration.pushManager.getSubscription = vi.fn(async () => subscription);

    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (String(url).includes("unsubscribe")) order.push("server");
      return { ok: true, status: 200, statusText: "OK", json: async () => ({ unsubscribed: 1 }) };
    }));

    await disablePush();
    // Server first: if the browser call failed after, we'd otherwise keep
    // pushing to an endpoint the user asked us to forget.
    expect(order).toEqual(["server", "browser"]);
  });
});
