# RANKWISE — System Architecture & Deployment Specification

**Document:** Technical Architecture & Deployment Spec  
**Version:** 2.0 (Zero-Runtime-LLM, Play Store Ready MVP)  
**Companion Document:** `prd.txt` (Product Requirements Document v1.1)  
**Target Environment:** Local Development (Windows + SQLite/PostgreSQL) & Zero-Cost Cloud MVP (Render + Supabase + Expo)

---

## 1. Architectural Philosophy: 100% Deterministic Food Intelligence

Rankwise eliminates runtime LLM API dependencies, external token quotas, and chatbot latency from user-facing flows. Every search, score, comparison, and scientific insight runs **100% deterministically** in Python + PostgreSQL (<50ms response time):

1. **Deterministic Evaluation Core:**
   - Nutritional unit normalization (per-serving to per-100g / per-100ml).
   - Missing value vs. explicit zero handling (`NULL` != `0.0`).
   - Category-specific Rankwise Score calculation (`SCORING_VERSION = "1.1.0"`) across 8 Indian packaged food categories.
2. **E-Commerce Grade Search & Craving Engine (`search_engine.py`):**
   - Pre-computed `search_tags` (sensory/craving adjectives such as `hot`, `spicy`, `masala`, `sweet`, `chocolatey`, `crunchy`, `crispy`, `creamy`, `cold`, `refreshing`, `savory`, `baked`, `high-protein`, `low-sugar`, `low-calorie`) stored and indexed on `products`.
   - Multi-field weighted matching across `name`, `brand`, `category`, `subcategory`, `ingredients_raw`, and `search_tags`.
   - Typo-tolerant fuzzy matching (`pg_trgm` similarity on PostgreSQL + normalized token/Levenshtein edit-distance matching on SQLite) and synonym expansion (e.g., `"hot"` -> spicy/masala snacks, instant noodles, soups).
3. **Contextual Scientific Insight Cards (No Chatbot Needed):**
   - Verified FSSAI, ICMR-NIN (2024), and WHO guidelines stored in `scientific_chunks` are matched deterministically from product ingredient/nutrient flags (e.g., palm oil vs. sunflower oil, added sugar thresholds, high sodium, dairy ice cream vs. vegetable-fat frozen dessert, non-sugar sweeteners) and surfaced directly on Product Detail and Side-by-Side Comparison cards with source citations.
4. **Actionable "Where to Buy" Deep Links:**
   - Zero-cost mobile `Linking.openURL` actions to search the product on **Blinkit**, **Swiggy Instamart**, **Zepto**, and **BigBasket**, plus **Find Nearby Stores** via Google Maps.
5. **At-a-Shop Shelf Compare & Habit Upgrade Ladder:**
   - `POST /api/v1/shelf-compare` ranks 2–6 shelf items (by `product_id` or free-text query) with explicit `exact`, `closest_sibling`, or `unmatched` disclosure.
   - Category-aware **"Level Up Your Habit"** educational cards (no synthetic numerical scores) guide gradual transitions from ultra-processed items to better packaged swaps and whole-food Indian alternatives.
6. **Hard-Blocking First-Launch Safety, Allergy & Zero-Sponsorship Gate:**
   - Root-level `SafetyTermsGate` persisted under `rankwise_terms_accepted_v1` in `AsyncStorage` (with a persistent "Terms & Safety" header link) requiring explicit acknowledgment before entering the app.

---

## 2. Technology Stack

| Layer | Technology | Role & Justification |
| :--- | :--- | :--- |
| **Mobile Frontend** | React Native (Expo Router) + TypeScript | 3-tab mobile UX (`Home`, `Explore`, `Compare`) + `Product Details`; Google Play Store / EAS ready. |
| **Backend API** | Python 3.11+ + FastAPI | High-performance async REST API, Pydantic validation, zero external LLM latency. |
| **Primary Database** | PostgreSQL 16 (`pg_trgm`) | Unified relational product catalog (700+ Indian products), scientific insights, and fuzzy trigram search (SQLite supported for zero-setup local dev/tests). |
| **Cloud Hosting** | Render (FastAPI) + Supabase (PostgreSQL) | $0/month MVP deployment requiring only `DATABASE_URL`—no external AI API keys or quota limits. |

---

## 3. Repository Directory Structure

```text
RANKWISE/
├── prd.txt                          # Product Requirements Document
├── ARCHITECTURE.md                  # System Architecture & Deployment Spec
├── DEPLOYMENT.md                    # $0/Month Supabase + Render + Expo runbook
├── render.yaml                      # Render Web Service blueprint
├── .env.example                     # Environment variable template
├── .gitignore
├── backend/
│   ├── requirements.txt
│   ├── alembic/                     # Database migrations
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point & /health endpoint
│   │   ├── config.py                # Pydantic settings (DATABASE_URL, ALLOWED_ORIGINS)
│   │   ├── database.py              # Async SQLAlchemy + pg_trgm/pgvector session setup
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   │   ├── product.py           # Products, nutrition (per 100g/ml), search_tags, score cache
│   │   │   ├── scoring.py           # Versioned category weights & score breakdowns
│   │   │   ├── rag.py               # Curated FSSAI / ICMR-NIN / WHO scientific chunks
│   │   │   ├── cache.py             # Persistent cache table (if needed)
│   │   │   └── user.py              # User preferences profile
│   │   ├── schemas/                 # Pydantic request/response contracts
│   │   ├── services/
│   │   │   ├── catalog_maintenance.py # Startup & CLI category override cleanup, rescoring, and tag refresh
│   │   │   ├── normalizer.py        # Serving-to-100g/ml conversion, search_tags extraction & NULL safety
│   │   │   ├── scoring_engine.py    # Pure deterministic 8-category scoring engine
│   │   │   ├── search_engine.py     # Multi-field weighted + typo-tolerant fuzzy + shelf-compare matching
│   │   │   └── insights_service.py  # Deterministic FSSAI/ICMR-NIN/WHO insights + Habit Upgrade Ladder
│   │   └── api/
│   │       └── v1/
│   │           ├── products.py      # Browse, fuzzy search, product details + insight cards + habit ladder
│   │           ├── compare.py       # Side-by-side comparison + shelf-compare + insights
│   │           └── craving.py       # Deterministic craving search + category filter & sorting
│   ├── scripts/
│   │   ├── seed_products.py         # Curated 29 Indian (IN) product loader
│   │   ├── import_openfoodfacts.py  # Open Food Facts India API v2 importer (700+ products)
│   │   ├── ingest_rag_docs.py       # Curated FSSAI/ICMR-NIN/WHO scientific guidelines loader
│   │   ├── enrich_search_tags.py    # Backfills search_tags & insights across existing DB products
│   │   ├── recategorize_products.py # Idempotent category override cleanup, rescoring, and tag refresh
│   │   └── bootstrap_cloud_db.py    # One-command Supabase database bootstrapper
│   └── tests/                       # Comprehensive deterministic unit & integration tests
└── mobile/                          # Expo Router (React Native + TypeScript) client
    ├── app.json
    ├── package.json
    ├── app/
    │   ├── (tabs)/                  # 3 tabs: index (Home), explore (Explore), compare (Compare)
    │   ├── shelf-compare.tsx        # "At a Shop? Shelf Compare" multi-item scanner/ranker
    │   └── product/[id].tsx         # Product Detail + Insights + Habit Ladder + Where to Buy links
    └── src/
        ├── api/                     # Typed FastAPI client
        ├── components/              # RankWiseLogo, AppDrawer, CategoryIcon, ScoreBadge, ProductCard, SafetyTermsGate, HabitUpgradeCard, WhereToBuySection, ScientificInsightsCard
        └── context/                 # Compare tray, drawer state, recent searches & category filter state
```

---

## 4. Database Schema Design (PostgreSQL)

- **`products`**:
  - `id` (UUID, PK), `name`, `brand`, `category`, `subcategory`, `market` (`VARCHAR(16)`, default `'IN'`), `barcode`, `image_url`
  - `package_size_g_ml`, `serving_size_g_ml`, `nutrition_unit_basis` (`"100g"` or `"100ml"`)
  - Standardized Nutrition (per 100g or 100ml — `NULL` means unknown, never `0`): `calories_kcal`, `total_carbs_g`, `total_sugars_g`, `added_sugars_g`, `protein_g`, `fibre_g`, `total_fat_g`, `saturated_fat_g`, `trans_fat_g`, `sodium_mg`
  - Ingredients & Search Metadata: `ingredients_raw`, `oils_and_fats` (JSONB), `additives` (JSONB), `allergens` (JSONB), `ingredient_flags` (JSONB), `search_tags` (JSONB — indexed craving & sensory descriptors)
  - Provenance & Score Cache: `data_source`, `last_verified_at`, `completeness_score` (`0.0–1.0`), `verification_status`, `rankwise_score`, `scoring_version`, `score_breakdown` (JSONB), `ai_summary` (deterministic summary text), `ai_pros_cons` (JSONB)
- **`scientific_chunks`**:
  - `id` (UUID, PK), `source_org` (`FSSAI`, `ICMR-NIN`, `WHO`), `document_title`, `source_url`, `topic_tag`, `chunk_text`

---

## 5. Deterministic 8-Category Scoring Engine (`scoring_engine.py`)

`SCORING_VERSION = "1.1.0"` evaluates standardized per-100g/100ml records across 8 Indian food categories (`chocolate_and_confectionery`, `biscuits_and_cookies`, `chips_and_savoury`, `ice_cream_and_frozen_desserts`, `packaged_beverages`, `breakfast_cereals_and_bars`, `dairy_and_spreads`, `instant_and_ready_to_eat`). Missing fields (`NULL`) are excluded from both numerator and denominator and lower `completeness_score`.

---

## 6. Deployment Blueprint ($0/Month MVP)

1. **Database (Supabase Free Tier):** Create a PostgreSQL instance, copy the Transaction Pooler URI (`:6543`), and run `python -m scripts.bootstrap_cloud_db` once from local PowerShell.
2. **Backend API (Render Free Web Service):** Deploy `backend/` via `render.yaml` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) with only `DATABASE_URL` and `ALLOWED_ORIGINS` configured.
3. **Keep-Alive:** Ping `GET /health` every 14 minutes via UptimeRobot (`SELECT 1` on PostgreSQL).
4. **Mobile Client (Expo / Google Play):** Set `EXPO_PUBLIC_API_URL` to the Render HTTPS endpoint and build Android AAB/APK via `eas build`.
