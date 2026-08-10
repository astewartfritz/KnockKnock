import { apiPost, apiGet, apiPatch, setToken } from "./client";
import type { UserProfile } from "../types";

interface SignupResult {
  user_id: string;
  token: string;
  tier: string;
  enriched?: boolean;
  message: string;
}

/** Persist the issued token so subsequent authenticated calls carry it. */
function adopt(result: SignupResult): SignupResult {
  setToken("user", result.token);
  return result;
}

export function signupTier1(email: string, zipCode: string) {
  return apiPost<SignupResult>("/api/signup/tier1", { email, zip_code: zipCode }).then(adopt);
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
  return apiPost<SignupResult>("/api/signup/tier2", params).then(adopt);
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
  return apiPost<SignupResult>("/api/signup/tier3", params).then(adopt);
}

export function getProfile(userId: string) {
  return apiGet<UserProfile>(`/api/signup/profile/${userId}`, undefined, "user");
}

export function updateSlider(userId: string, value: number) {
  return apiPatch<{ user_id: string; serendipity_slider: number }>(
    `/api/signup/profile/${userId}/slider`,
    { serendipity_slider: value },
    "user"
  );
}

export function updatePreferences(userId: string, preferences: Record<string, unknown>) {
  return apiPatch<{ user_id: string; updated: string[] }>(
    `/api/signup/profile/${userId}/preferences`,
    preferences,
    "user"
  );
}
