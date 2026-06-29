export type FeedbackSignal =
  | "dismissed"
  | "saved"
  | "navigated"
  | "went_liked"
  | "went_disliked"
  | "not_interested";

export interface Knock {
  id: string;
  user_id: string;
  event_id: string;
  triggered_by: string;
  channel: string;
  precision_score: number;
  serendipity_score: number;
  cluster_id: string;
  explain_text: string;
  delivered_at: string | null;
  seen_at: string | null;
  feedback: string | null;
  feedback_at: string | null;
  feedback_value: number;
  created_at: string;
}

export interface ScoredKnock {
  event_id: string;
  event_name: string;
  category: string;
  distance_miles: number;
  score: number;
  precision: number;
  explain: string;
}
