"use client";
import { useState, useEffect, useCallback } from "react";
import { evaluateKnocks } from "@knock/shared";
import type { ScoredKnock, FeedbackSignal } from "@knock/shared";
import { getUserId } from "./session";
import { getCurrentPosition } from "./geo";
import { dispatchFeedback } from "./knockActions";

export function useLiveKnocks() {
  const [knocks, setKnocks] = useState<ScoredKnock[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [signedIn, setSignedIn] = useState(false);

  const refresh = useCallback(async () => {
    const userId = getUserId();
    if (!userId) {
      setSignedIn(false);
      setLoading(false);
      return;
    }
    setSignedIn(true);
    setLoading(true);
    setError("");
    try {
      const [lat, lng] = await getCurrentPosition();
      const result = await evaluateKnocks(userId, lat, lng);
      setKnocks(result.knocks);
    } catch (err: any) {
      setError(err.detail || err.message || "Couldn't load knocks");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const react = useCallback(async (eventId: string, signal: FeedbackSignal) => {
    setKnocks((prev) => prev.filter((k) => k.event_id !== eventId));
    try {
      await dispatchFeedback(eventId, signal);
    } catch {
      // best-effort — the card is already gone from the feed either way
    }
  }, []);

  return { knocks, loading, error, signedIn, refresh, react };
}
