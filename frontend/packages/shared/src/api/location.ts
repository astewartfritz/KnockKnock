import { apiPost } from "./client";

interface LocationResult {
  knocks: Array<{
    knock_id: string;
    event_id: string;
    event_name: string;
    category: string;
    distance_miles: number;
    score: number;
    explain: string;
  }>;
  evaluated: number;
  suppressed_by_schedule: number;
  cluster_id: string | null;
}

export function updateLocation(lat: number, lng: number) {
  return apiPost<LocationResult>("/api/location/update", { lat, lng }, "user");
}
