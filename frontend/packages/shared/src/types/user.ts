export type SignupTier = "tier_1" | "tier_2" | "tier_3";

export interface UserPreferences {
  categories: string[];
  price_tier: number;
  adventure_level: number;
  max_range_miles: number;
  active_days: string[];
  active_hours_start: number;
  active_hours_end: number;
  has_kids: boolean;
  kids_age_range: string;
}

export interface CensusEnrichment {
  tract_id: string;
  median_income: number;
  median_age: number;
  population_density: number;
  family_size_avg: number;
  education_bachelor_pct: number;
  home_ownership_pct: number;
  race_diversity_index: number;
  pulled_at: string;
}

export interface UserProfile {
  id: string;
  email: string;
  zip_code: string;
  census_tract_id: string;
  signup_tier: SignupTier;
  email_verified: boolean;
  age_bracket: string;
  income_tier: number;
  family_status: string;
  preferences: UserPreferences;
  serendipity_slider: number;
  census: CensusEnrichment | null;
  knocked_recently: string[];
  feedback_count: number;
  created_at: string;
  updated_at: string;
}
