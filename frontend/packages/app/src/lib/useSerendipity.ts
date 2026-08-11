"use client";
import { useState, useEffect, useCallback, useRef } from "react";
import { getProfile, updateSlider } from "@knock/shared";
import { getUserId, isSignedIn } from "./session";

const DEFAULT_SLIDER = 0.3;

// Long enough that dragging the slider doesn't fire a request per step, short
// enough that letting go feels like it took effect immediately.
const COMMIT_DELAY_MS = 400;

/**
 * The serendipity slider, wired to the value the server actually holds.
 *
 * It used to start at a hardcoded 0.3 regardless of what the user had saved,
 * and changing it saved to the server without re-scoring anything on screen —
 * so the control both misreported the current setting and appeared to do
 * nothing until a reload.
 */
export function useSerendipity(onCommitted?: () => void) {
  const [value, setValue] = useState(DEFAULT_SLIDER);
  const [saving, setSaving] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Held in a ref so changing the callback doesn't re-create the handler and
  // strand a pending commit.
  const committed = useRef(onCommitted);
  useEffect(() => {
    committed.current = onCommitted;
  }, [onCommitted]);

  useEffect(() => {
    const userId = getUserId();
    if (!userId || !isSignedIn()) return;
    getProfile(userId)
      .then((profile) => setValue(profile.serendipity_slider))
      .catch(() => {
        // Keep the default; the feed still works without the saved value.
      });
  }, []);

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  const change = useCallback((next: number) => {
    setValue(next);                       // stay responsive while dragging

    const userId = getUserId();
    if (!userId || !isSignedIn()) return; // signed-out preview is local only

    if (timer.current) clearTimeout(timer.current);
    setSaving(true);
    timer.current = setTimeout(async () => {
      try {
        await updateSlider(userId, next);
        committed.current?.();            // re-score against the new setting
      } catch {
        // non-fatal — the slider still reflects the user's choice locally
      } finally {
        setSaving(false);
      }
    }, COMMIT_DELAY_MS);
  }, []);

  return { value, change, saving };
}
