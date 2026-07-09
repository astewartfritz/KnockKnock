import { sendKnock, submitFeedback } from "@knock/shared";
import type { FeedbackSignal } from "@knock/shared";
import { getUserId } from "./session";

/**
 * The scoring endpoints (evaluate/location-update) only return candidate
 * events, not a dispatched Knock — feedback needs a real knock_id, so we
 * lazily dispatch one (POST /api/knocks/send) the first time the user
 * reacts to an event, then submit feedback against it.
 */
export async function dispatchFeedback(
  eventId: string,
  signal: FeedbackSignal,
  existingKnockId?: string
): Promise<string> {
  const userId = getUserId();
  if (!userId) throw new Error("Not signed in");
  const knockId = existingKnockId || (await sendKnock(userId, eventId, "manual")).knock_id;
  await submitFeedback(knockId, signal);
  return knockId;
}
