"use client";
import {
  getPushPublicKey,
  subscribePush,
  unsubscribePush,
} from "@knock/shared";

export type PushSupport =
  | "ready"
  | "unsupported"        // browser has no service worker / push API
  | "denied"             // user blocked notifications
  | "unconfigured"       // server has no VAPID keys
  | "unreachable";       // browser could not reach its push service

/**
 * pushManager.subscribe() contacts the browser vendor's push service (FCM for
 * Chrome, Mozilla autopush for Firefox). When that host is unreachable —
 * offline, a restrictive network, or a blocked endpoint — the promise can hang
 * indefinitely rather than rejecting, which would leave the UI spinning
 * forever. Bound it so the user gets an answer either way.
 */
const SUBSCRIBE_TIMEOUT_MS = 15000;

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return Promise.race([
    promise,
    new Promise<T>((_, reject) =>
      setTimeout(() => reject(new Error("PUSH_SERVICE_TIMEOUT")), ms)
    ),
  ]);
}

/**
 * The VAPID public key arrives base64url-encoded, but PushManager.subscribe
 * wants raw bytes. Returns an ArrayBuffer because that satisfies BufferSource
 * regardless of how the DOM lib types typed arrays.
 */
function urlBase64ToBuffer(base64: string): ArrayBuffer {
  const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
  const raw = atob(padded.replace(/-/g, "+").replace(/_/g, "/"));
  const bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
  return bytes.buffer;
}

export function pushSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window
  );
}

export async function registerServiceWorker(): Promise<ServiceWorkerRegistration | null> {
  if (!pushSupported()) return null;
  return navigator.serviceWorker.register("/sw.js", { scope: "/" });
}

export async function currentSubscription(): Promise<PushSubscription | null> {
  if (!pushSupported()) return null;
  const registration = await navigator.serviceWorker.getRegistration("/");
  if (!registration) return null;
  return registration.pushManager.getSubscription();
}

/**
 * Register the worker, ask permission, subscribe, and hand the subscription
 * to the server. Returns why it could not proceed rather than throwing, so
 * the UI can explain itself.
 */
export async function enablePush(): Promise<{ status: PushSupport; detail?: string }> {
  if (!pushSupported()) return { status: "unsupported" };

  const { public_key, available, reason } = await getPushPublicKey();
  if (!available || !public_key) {
    return { status: "unconfigured", detail: reason };
  }

  const permission = await Notification.requestPermission();
  if (permission !== "granted") return { status: "denied" };

  const registration = (await registerServiceWorker())!;
  // Wait for activation, otherwise pushManager may reject on a fresh install.
  await navigator.serviceWorker.ready;

  const existing = await registration.pushManager.getSubscription();
  let subscription = existing;
  if (!subscription) {
    try {
      subscription = await withTimeout(
        registration.pushManager.subscribe({
          // Required by browsers: payloads must be encrypted end to end.
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToBuffer(public_key),
        }),
        SUBSCRIBE_TIMEOUT_MS
      );
    } catch (err: any) {
      if (err?.message === "PUSH_SERVICE_TIMEOUT") {
        return {
          status: "unreachable",
          detail: "Couldn't reach your browser's push service. Check your connection and try again.",
        };
      }
      return { status: "unreachable", detail: err?.message || "Push subscription failed." };
    }
  }

  await subscribePush(subscription.toJSON() as PushSubscriptionJSON);
  return { status: "ready" };
}

export async function disablePush(): Promise<void> {
  const subscription = await currentSubscription();
  if (!subscription) {
    await unsubscribePush();
    return;
  }
  // Drop it server-side first; if the browser unsubscribe fails we would
  // otherwise keep pushing to an endpoint the user asked us to forget.
  await unsubscribePush(subscription.endpoint);
  await subscription.unsubscribe();
}
