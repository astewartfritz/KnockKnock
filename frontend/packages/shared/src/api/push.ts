import { apiGet, apiPost } from "./client";

export interface PushKeyResult {
  public_key: string;
  available: boolean;
  reason: string;
}

export interface PushStatusResult {
  available: boolean;
  reason: string;
  subscriptions: number;
}

export interface PushSendReport {
  sent: number;
  failed: number;
  pruned: number;
  skipped_reason: string;
}

/** Public — the client needs the VAPID public key before it can subscribe. */
export function getPushPublicKey() {
  return apiGet<PushKeyResult>("/api/push/public-key");
}

export function getPushStatus() {
  return apiGet<PushStatusResult>("/api/push/status", undefined, "user");
}

export function subscribePush(subscription: PushSubscriptionJSON) {
  return apiPost<{ subscribed: boolean; subscriptions: number; available: boolean }>(
    "/api/push/subscribe",
    { endpoint: subscription.endpoint, keys: subscription.keys },
    "user"
  );
}

export function unsubscribePush(endpoint?: string) {
  return apiPost<{ unsubscribed: number; subscriptions: number }>(
    "/api/push/unsubscribe",
    { endpoint: endpoint || "" },
    "user"
  );
}

export function sendTestPush() {
  return apiPost<PushSendReport>("/api/push/test", undefined, "user");
}
