import { apiPost, apiGet } from "./client";
import type { KnockEvent } from "../types";

interface CreateEventResult {
  event_id: string;
  message: string;
}

interface EventListResult {
  events: KnockEvent[];
  count: number;
}

export function createEvent(params: {
  owner_id: string;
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
  return apiPost<CreateEventResult>("/api/events/create", params);
}

export function listEvents(category?: string, ownerId?: string, limit = 50) {
  const params: Record<string, string | number> = { limit };
  if (category) params.category = category;
  if (ownerId) params.owner_id = ownerId;
  return apiGet<EventListResult>("/api/events/list", params);
}

export function getEvent(eventId: string) {
  return apiGet<KnockEvent>(`/api/events/${eventId}`);
}

export function deactivateEvent(eventId: string) {
  return apiPost<{ event_id: string; status: string }>(`/api/events/${eventId}/deactivate`);
}
