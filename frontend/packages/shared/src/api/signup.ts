import { apiPost, apiGet, apiPatch } from "./client";
import type { UserProfile } from "../types";

interface SignupResult {
  user_id: string;
  tier: string;
  enriched?: boolean;
  message: string;
}

export function signupTier1(email: string, zipCode: string) {
  return apiPost<SignupResult>("/api/signup/tier1", { email, zip_code: zipCode });
}

export function signupTier2(params: {
  email: string;
  zip_code: string;
  age_bracket: string;
  income_tier: number;
  family_status: string;
  preferred_categories: string[];
  price_tier: number;
  adventure_level: number;
  max_range_miles: number;
  has_kids: boolean;
}) {
  return apiPost<SignupResult>("/api/signup/tier2", params);
}

export function signupTier3(params: {
  email: string;
  zip_code: string;
  age_bracket?: string;
  income_tier?: number;
  family_status?: string;
  preferred_categories: string[];
  price_tier: number;
  adventure_level: number;
  max_range_miles: number;
  has_kids: boolean;
}) {
  return apiPost<SignupResult>("/api/signup/tier3", params);
}

export function getProfile(userId: string) {
  return apiGet<UserProfile>(`/api/signup/profile/${userId}`);
}

export function updateSlider(userId: string, value: number) {
  return apiPatch<{ user_id: string; serendipity_slider: number }>(
    `/api/signup/profile/${userId}/slider`,
    { serendipity_slider: value }
  );
}

export function updatePreferences(userId: string, preferences: Record<string, unknown>) {
  return apiPatch<{ user_id: string; updated: string[] }>(
    `/api/signup/profile/${userId}/preferences`,
    preferences
  );
}
