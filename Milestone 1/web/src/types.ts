// Shapes of /api/options and /api/recommend (see src/api.py and src/models.py).

export type Budget = "low" | "medium" | "high";

export interface BudgetOption {
  value: Budget;
  label: string; // e.g. "Medium (₹401–800 for two)"
  min: number;
  max: number | null; // null = open-ended band
}

export interface Options {
  anywhere_label: string;
  all_cuisines_label: string;
  locations: string[];
  cuisines: string[];
  budgets: BudgetOption[];
  defaults: { budget: Budget; cuisine: string; min_rating: number; limit: number };
  limits: { max_results: number; rating_min: number; rating_max: number; max_preference_chars: number };
}

/** What the form holds. "" means "Anywhere" for location and "All cuisines" for cuisine. */
export interface Preferences {
  location: string;
  budget: Budget;
  cuisine: string;
  min_rating: number;
  limit: number;
  additional_preferences: string;
}

export type FieldName = keyof Preferences;

export interface Recommendation {
  id: string;
  name: string;
  location: string;
  cuisine: string; // comma-separated, straight from the catalog
  rating: number;
  estimated_cost_for_two: number;
  explanation: string;
  votes: number;
  online_order: boolean;
  book_table: boolean;
}

export interface RecommendResponse {
  summary: string;
  recommendations: Recommendation[];
  candidate_count: number;
  used_fallback: boolean;
  total_matches: number;
  message: string;
  errors: Partial<Record<FieldName, string>>;
}
