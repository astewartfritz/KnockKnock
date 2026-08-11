export interface GeoFence {
  points: [number, number][];
  radius_meters: number;
}

export interface DemographicTag {
  age_brackets: string[];
  income_tiers: number[];
  family_statuses: string[];
  interests: string[];
}

export interface KnockEvent {
  id: string;
  owner_id: string;
  name: string;
  description: string;
  category: string;
  price_tier: number;
  location_name: string;
  address: string;
  geo_fence: GeoFence | null;
  time_start: string;
  time_end: string;
  repeat: string;
  target_demographics: DemographicTag;
  tags: string[];
  image_url: string;
  website: string;
  knock_count: number;
  conversion_count: number;
  is_active: boolean;
  is_expired: boolean;
  created_at: string;
  updated_at: string;
}
