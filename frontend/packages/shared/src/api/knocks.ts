import { apiPost, apiGet } from "./client";
import type { ScoredKnock, FeedbackSignal, Knock } from "../types";

interface EvaluateResult {
  user_id: string;
  knocks: ScoredKnock[];
  candidates_evaluated: number;
  above_threshold: number;
  cluster_id: string | null;
}

interface SendKnockResult {
  knock_id: string;
  event_id: string;
  explain: string;
  score: number;
}

interface FeedbackResult {
  knock_id: string;
  signal: string;
  value: number;
}

interface KnockHistoryResult {
  user_id: string;
  knocks: Knock[];
  count: number;
}

export function evaluateKnocks(userId: string, lat: number, lng: number) {
  return apiPost<EvaluateResult>("/api/knocks/evaluate", {
    user_id: userId,
    lat,
    lng,
  });
}

export function sendKnock(userId: string, eventId: string, triggeredBy = "manual") {
  return apiPost<SendKnockResult>("/api/knocks/send", {
    user_id: userId,
    event_id: eventId,
    triggered_by: triggeredBy,
  });
}

export function submitFeedback(knockId: string, signal: FeedbackSignal) {
  return apiPost<FeedbackResult>("/api/knocks/feedback", {
    knock_id: knockId,
    signal,
  });
}

export function getKnockHistory(userId: string, limit = 20) {
  return apiGet<KnockHistoryResult>(`/api/knocks/history/${userId}`, { limit });
}
