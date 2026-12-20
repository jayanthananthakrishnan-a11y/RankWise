/**
 * Typed FastAPI client for Rankwise backend endpoints (100% deterministic runtime).
 */

export const API_BASE_URL = (
  process.env.EXPO_PUBLIC_API_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export interface CategoryRule {
  field_name: string;
  display_label: string;
  direction: 'penalty' | 'reward';
  weight: number;
  best_value: number;
  worst_value: number;
  unit: string;
}

export interface CategoryMetadata {
  category: string;
  display_name: string;
  unit_basis: string;
  scoring_version: string;
  description: string;
  product_count?: number;
  nutrient_rules: CategoryRule[];
}

export interface ScientificInsight {
  topic_tag: string;
  title: string;
  summary: string;
  source_org: string;
  document_title: string;
  source_url: string | null;
}

export interface HabitUpgradeLadder {
  category: string;
  headline: string;
  starting_point: string;
  better_packaged_swap: string;
  whole_food_upgrade: string;
  practical_tip: string;
}

export interface ProductSummary {
  id: string;
  name: string;
  brand: string;
  category: string;
  subcategory: string | null;
  market: string;
  image_url: string | null;
  nutrition_unit_basis: string;
  package_size_g_ml: number | null;
  serving_size_g_ml: number | null;
  rankwise_score: number | null;
  scoring_version: string | null;
  completeness_score: number;
  verification_status: string;
}

export interface ScoreBreakdown {
  rankwise_score: number | null;
  is_scoreable: boolean;
  category: string;
  scoring_version: string;
  completeness_score: number;
  confidence_tier: 'high' | 'medium' | 'low';
  base_nutrient_score: number | null;
  ingredient_modifier_total: number;
  component_scores: Record<string, Record<string, unknown>>;
  ingredient_modifiers: Array<{ key: string; delta: number; reason: string }>;
  strengths: string[];
  weaknesses: string[];
  missing_data_notes: string[];
}

export interface ProductDetail extends ProductSummary {
  barcode: string | null;
  description: string | null;
  calories_kcal: number | null;
  total_carbs_g: number | null;
  total_sugars_g: number | null;
  added_sugars_g: number | null;
  protein_g: number | null;
  fibre_g: number | null;
  total_fat_g: number | null;
  saturated_fat_g: number | null;
  trans_fat_g: number | null;
  sodium_mg: number | null;
  ingredients_raw: string | null;
  oils_and_fats: string[] | null;
  additives: string[] | null;
  allergens: string[] | null;
  ingredient_flags: Record<string, unknown> | null;
  search_tags: string[] | null;
  ai_summary: string | null;
  ai_pros_cons: {
    pros?: string[];
    cons?: string[];
    missing_notes?: string[];
  } | null;
  data_source: string;
  field_sources: Record<string, unknown> | null;
  last_verified_at: string | null;
  score_breakdown: ScoreBreakdown | null;
  category_rank: number | null;
  category_total: number | null;
  similar_alternatives: ProductSummary[];
  scientific_insights: ScientificInsight[];
  habit_ladder: HabitUpgradeLadder | null;
}

export interface ProductListResponse {
  total: number;
  limit: number;
  offset: number;
  items: ProductSummary[];
}

export interface NutrientComparisonRow {
  nutrient_key: string;
  label: string;
  unit: string;
  direction: 'lower_is_better' | 'higher_is_better' | 'neutral';
  values_by_product: Record<string, number | null>;
  best_product_ids: string[];
}

export interface CompareResponse {
  products: ProductDetail[];
  winner_product_id: string | null;
  winner_name: string | null;
  cross_category_warning: string | null;
  nutrition_matrix: NutrientComparisonRow[];
  explanation: string;
  scientific_insights: ScientificInsight[];
  disclaimer: string;
}

export interface CravingMatchItem {
  product: ProductSummary;
  relevance_score: number;
  combined_score: number;
  match_reasons: string[];
}

export interface CravingResponse {
  query: string;
  market: string;
  sort_by?: string;
  limit?: number | null;
  offset?: number;
  interpreted_intent: {
    categories: string[];
    keywords: string[];
    target_tags: string[];
    texture_tags: string[];
    flavour_tags: string[];
    nutritional_focus: string[];
    fuzzy_corrections: Record<string, string>;
    intent_summary: string;
  };
  total_matches: number;
  category_counts?: Record<string, number>;
  results: CravingMatchItem[];
  habit_ladder: HabitUpgradeLadder | null;
}

export interface ShelfItemInput {
  query?: string;
  product_id?: string;
}

export interface ShelfRankedItem {
  input_query: string;
  match_type: 'exact' | 'closest_sibling' | 'unmatched';
  matched_note: string | null;
  shelf_rank: number | null;
  product: ProductSummary | null;
}

export interface ShelfCompareResponse {
  market: string;
  best_shelf_pick: ShelfRankedItem | null;
  ranked_items: ShelfRankedItem[];
  summary: string;
  scientific_insights: ScientificInsight[];
  disclaimer: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const resp = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  });

  const text = await resp.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { detail: text };
    }
  }

  if (!resp.ok) {
    const detail =
      typeof parsed === 'object' && parsed !== null && 'detail' in parsed
        ? String((parsed as { detail: unknown }).detail)
        : `Request failed with status ${resp.status}`;
    throw new ApiError(resp.status, detail);
  }

  return parsed as T;
}

export const rankwiseApi = {
  getCategories: () => request<CategoryMetadata[]>('/api/v1/categories'),

  getProducts: (params: {
    category?: string;
    market?: string;
    q?: string;
    sort_by?: 'score_desc' | 'score_asc' | 'name_asc';
    limit?: number;
    offset?: number;
  }) => {
    const search = new URLSearchParams();
    if (params.category) search.set('category', params.category);
    if (params.market) search.set('market', params.market);
    if (params.q) search.set('q', params.q);
    if (params.sort_by) search.set('sort_by', params.sort_by);
    if (params.limit !== undefined) search.set('limit', String(params.limit));
    if (params.offset !== undefined) search.set('offset', String(params.offset));
    const qs = search.toString();
    return request<ProductListResponse>(`/api/v1/products${qs ? `?${qs}` : ''}`);
  },

  getProductDetail: (productId: string) =>
    request<ProductDetail>(`/api/v1/products/${encodeURIComponent(productId)}`),

  compareProducts: (productIds: string[]) =>
    request<CompareResponse>('/api/v1/compare', {
      method: 'POST',
      body: JSON.stringify({ product_ids: productIds }),
    }),

  searchCraving: (params: {
    query: string;
    market?: string;
    category?: string;
    sort_by?: 'score_desc' | 'score_asc' | 'name_asc' | 'relevance';
    limit?: number | null;
    offset?: number;
  }) =>
    request<CravingResponse>('/api/v1/craving', {
      method: 'POST',
      body: JSON.stringify({
        query: params.query,
        market: params.market || 'IN',
        category: params.category || null,
        sort_by: params.sort_by || 'score_desc',
        limit: params.limit === undefined ? 25 : params.limit,
        offset: params.offset || 0,
      }),
    }),

  shelfCompare: (items: ShelfItemInput[], market = 'IN') =>
    request<ShelfCompareResponse>('/api/v1/shelf-compare', {
      method: 'POST',
      body: JSON.stringify({ items, market }),
    }),
};
