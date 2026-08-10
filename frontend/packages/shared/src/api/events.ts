import { apiPost, apiGet, setToken } from "./client";
import type { KnockEvent } from "../types";

interface CreateEventResult {
  event_id: string;
  message: string;
}

interface EventListResult {
  events: KnockEvent[];
  count: number;
}

interface ClaimOwnerResult {
  owner_id: string;
  token: string;
}

/** Claim an owner identity and persist the token that scopes owner writes. */
export function claimOwner(ownerId: string) {
  return apiPost<ClaimOwnerResult>("/api/events/claim", { owner_id: ownerId }).then((result) => {
    setToken("owner", result.token);
    return result;
  });
}

export function createEvent(params: {
  name: string;
  description?: string;
  category?: string;
  price_tier?: number;
  location_name?: string;
  address?: string;
  geo_fence_points: [number, number][];
  time_start?: string;
  time_end?: string;
  target_age_brackets?: string[];
  target_income_tiers?: number[];
  target_family_statuses?: string[];
  target_interests?: string[];
  tags?: string[];
  image_url?: string;
  website?: string;
}) {
  return apiPost<CreateEventResult>("/api/events/create", params, "owner");
}

/** Public discovery listing of active events. */
export function listEvents(category?: string, limit = 50) {
  const params: Record<string, string | number> = { limit };
  if (category) params.category = category;
  return apiGet<EventListResult>("/api/events/list", params);
}

/** The authenticated owner's own events, including inactive ones and stats. */
export function listMyEvents() {
  return apiGet<EventListResult>("/api/events/mine", undefined, "owner");
}

export function getEvent(eventId: string) {
  return apiGet<KnockEvent>(`/api/events/${eventId}`);
}

export function deactivateEvent(eventId: string) {
  return apiPost<{ event_id: string; status: string }>(
    `/api/events/${eventId}/deactivate`,
    undefined,
    "owner"
  );
}
