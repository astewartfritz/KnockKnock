import { sendKnock, submitFeedback } from "@knock/shared";
import type { FeedbackSignal } from "@knock/shared";
import { isSignedIn } from "./session";

/**
 * The scoring endpoints (evaluate/location-update) return candidate events,
 * not a dispatched Knock — feedback needs a real knock_id, so we lazily
 * dispatch one the first time the user reacts, then rate it.
 */
export async function dispatchFeedback(
  eventId: string,
  signal: FeedbackSignal,
  existingKnockId?: string
): Promise<string> {
  if (!isSignedIn()) throw new Error("Not signed in");
  const knockId = existingKnockId || (await sendKnock(eventId, "manual")).knock_id;
  await submitFeedback(knockId, signal);
  return knockId;
}
