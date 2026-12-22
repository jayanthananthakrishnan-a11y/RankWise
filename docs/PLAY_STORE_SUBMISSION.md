# RankWise — Google Play Store Submission Reference

**App Name:** `RankWise`  
**Package ID (`android.package`):** `com.jayanth.rankwise`  
**Version:** `1.0.0` (`versionCode: 1`)  
**Production API:** `https://rankwise-api-11kh.onrender.com` (HTTPS)  
**Target Market:** India (`market: "IN"`)

---

## 1. Store Listing Copy

### App Title (max 30 chars)
`RankWise — Indian Food Ranks` *(28 characters)*

### Short Description (max 80 chars)
`Compare Indian packaged snacks, drinks & chocolates with transparent scores.` *(76 characters)*

### Full Description (max 4,000 chars)

```text
Stop guessing behind flashy front-of-pack claims. RankWise helps you compare Indian packaged snacks, chocolates, biscuits, drinks, ice creams, cereals, dairy spreads, and instant meals side by side using transparent, standardized per-100g/100ml nutrition data.

BUILT FOR EVERYDAY CRAVINGS & INDIAN STORE SHELVES
Don't give up what you enjoy—discover comparatively smarter options for the exact craving you have right now:
• Search by Craving or Mood: Type queries like "hot & spicy snack", "creamy ice cream", "chocolatey & crunchy", or "refreshing drink without too much sugar" with instant typeahead suggestions.
• At a Shop? Shelf Compare: Standing in front of a grocery aisle? Enter 2 to 6 items in front of you (snacks, cold drinks, biscuits, chocolates, tubs, or spreads) to rank them from highest to lowest RankWise Score—with automatic closest-sibling matching when an exact flavour isn't listed yet.
• Side-by-Side Nutrition Matrix: Line up 2 to 4 products on standardized per-100g or per-100ml rows (Calories, Total & Added Sugars, Protein, Dietary Fibre, Total/Saturated/Trans Fat, Sodium, Ingredients, Oils & Allergens) so packs can't hide behind tiny serving sizes.
• 8 Tailored Indian Categories: Every product is scored transparently from 0 to 100 within its own category across 900+ verified Indian packaged foods (curated Indian labels + Open Food Facts India records).
• Strict Missing-Data Honesty: When a manufacturer omits a field (such as Added Sugars or Dietary Fibre), RankWise displays "Not listed (N/A)" and lowers the product's data completeness indicator—never assuming missing nutrients are zero.
• Evidence-Grounded Nutrition Notes & Habit Ladders: View concise notes grounded in FSSAI, ICMR-NIN, and WHO public guidance alongside practical 3-step Habit Upgrade Ladders.
• Convenience Store Links: Jump directly to product searches on Blinkit, Swiggy Instamart, Zepto, BigBasket, or nearby supermarkets on Google Maps.

ZERO SPONSORSHIP & DETERMINISTIC TRANSPARENCY
RankWise accepts zero brand sponsorships, paid placements, or promotional boosts. Every score is computed deterministically by transparent category rules rather than opaque black-box ratings or AI guesswork.

IMPORTANT SAFETY, MEDICAL & ALLERGY NOTICE
RankWise is built strictly for educational, research, and informational demonstration purposes only. It is NOT a medical device and is NOT a substitute for a qualified physician, allergist, or registered dietitian. Do not rely on RankWise to manage food allergies, intolerances, medical conditions, or religious dietary rules. Manufacturers frequently reformulate recipes and batch allergen warnings—always consult a healthcare professional and cross-check the physical product wrapper directly before purchasing or consuming any food item.
```
*(2,789 characters — well within Google Play's 4,000-character limit)*

---

## 2. Google Play Data Safety Declaration

Based strictly on code inspection of `mobile/app/`, `mobile/src/`, `mobile/app.json`, and `mobile/package.json`:

| Data Safety Question | Exact Answer | Codebase Evidence |
|---|---|---|
| **Does your app collect or share any of the required user data types?** | **No** *(or declare ephemeral "App interactions / In-app search history" only if Play Console prompts for search text sent to the backend)* | Read below carefully for Google Play's strict definition of "Collect". |

### Recommended Play Console Selection & Technical Breakdown

1. **Accounts & Authentication:**
   - **Account creation supported?** **No** (`RankWise` has zero login, signup, user IDs, email fields, or profiles).
2. **Permissions & Device Access:**
   - Camera / Microphone / Location / Contacts / Storage / Phone / Bluetooth: **None requested** (`mobile/app.json` declares zero dangerous Android permissions; only standard `INTERNET` access is used).
   - No advertising IDs (`AD_ID`), no analytics SDKs (no Firebase/Amplitude/Mixpanel), and no crash-reporting SDKs.
3. **On-Device Storage (`@react-native-async-storage/async-storage`):**
   - `rankwise_terms_accepted_v1`: boolean `'true'` saved locally on-device (`SafetyTermsGate.tsx`). Never transmitted off-device.
   - `rankwise_recent_searches_v1`: up to 6 recent text searches saved locally (`CompareContext.tsx`), user-clearable anytime. Never automatically uploaded.
   - In-memory state only: `compareItems` queue (up to 4 product IDs).
4. **Network Requests (`mobile/src/api/client.ts` -> `https://rankwise-api-11kh.onrender.com`):**
   - Every API call sends **only anonymous catalog queries** (`q`, `category`, `market="IN"`, `product_ids`, or shelf item query strings) over **HTTPS/TLS** (`https://rankwise-api-11kh.onrender.com`) with **zero user identifiers, zero cookies, and zero device identifiers**.
   - **External Links (`Linking.openURL`):** Triggered only when the user explicitly taps a store search button (`WhereToBuySection.tsx` -> Blinkit, Swiggy Instamart, Zepto, BigBasket, Google Maps) or scientific source link (`ScientificInsightsCard.tsx`). Opens the user's browser/external app with zero affiliate/tracking IDs.
   - **How to answer Google Play Data Safety cleanly:**
     - Under *"Does your app collect or share any of the required user data types?"*:
       - Standard API search queries (`q` / `query` / `items`) are processed **ephemerally** in-memory to return matching products and are **not linked to any user identity** (`Data is processed ephemerally` is excluded from "Collected" under Google Play's Data Safety policy, AND **Shared = No**).
       - **Note on Render HTTP Access Logs:** Like all cloud hosts, Render's reverse proxy records standard transient server/IP access logs for DDoS/availability protection. In Play Console:
         - **Is all user data collected by your app encrypted in transit?** -> **Yes** (strictly `https://rankwise-api-11kh.onrender.com` and `https://` product images/links).
         - **Does your app provide a way for users to request that their data is deleted?** -> Not applicable when **No data collected** (no user accounts or stored personal records exist).
         - If a reviewer asks about search queries (`POST /api/v1/craving`, `POST /api/v1/shelf-compare`), either mark **"No user data collected or shared"** (citing ephemeral anonymous catalog lookup + zero PII) OR if preferring maximum conservatism, disclose **App activity -> In-app search history** as **Collected: Yes (Ephemeral only)**, **Shared: No**, **Required for core functionality**.

---

## 3. Content Rating (IARC Questionnaire)

| Category / Question | Exact Answer | Reason |
|---|---|---|
| **App Category (IARC)** | **Reference, News, or Educational** *(or **Utilities / Productivity / Information**; Play Store App Category: **Food & Drink** or **Health & Fitness**)* | Nutritional label reference and packaged food comparison tool. |
| **Violence / Fear / Sexual Content / Profanity** | **No** | Purely informational nutrition & ingredient tables. |
| **Alcohol, Tobacco, or Controlled Substances** | **No** | Catalog covers everyday packaged foods/snacks/beverages/dairy/cereals only. |
| **User-Generated Content (Chat, Comments, Uploads)** | **No** | Zero runtime chatbot, zero user reviews/comments/uploads. |
| **Shares User Location / Personal Info with Third Parties** | **No** | Zero location access; zero third-party data sharing. |
| **Digital Purchases / Ads / Gambling** | **No** | 100% free, zero IAPs, zero ads. |
| **Expected IARC Rating** | **Everyone / PEGI 3 / Rated for 3+** | Clean consumer reference utility. |

---

## 4. Google Play "Health Apps" & Nutrition Disclaimer Declaration

Google Play requires every app that touches food, nutrition, or wellness to complete the **Health Content & Services Declaration** (`App content -> Health apps`):

1. **Select Health Features Present:**
   - Select **ONLY** **"Nutrition and fitness"** *(specifically informational food/nutrition comparison — or if listed cleanly under **"Other -> Informational nutrition reference"**)*.
   - Do **NOT** select Clinical decision support, Medical diagnosis/treatment, Disease management, Medication tracking, or Emergency care.
2. **Medical Device / Clinical Claims:**
   - **Does your app claim to diagnose, treat, cure, or prevent any disease or medical condition?** -> **No.**
3. **In-App & Store Listing Compliance (Already Implemented in Code):**
   - **Hard-Blocking First-Launch Safety Gate (`mobile/src/components/SafetyTermsGate.tsx`):** Users must read and explicitly check **"I Understand & Agree"** before entering the app, confirming:
     - Educational, research, and informational demonstration scope only.
     - Explicit medical, allergy, and religious dietary warning directing users to consult a qualified physician/medical professional and cross-check physical product wrappers.
     - Zero sponsorship / paid placement independence and zero liability terms.
   - **Persistent Re-Access:** Top-left Hamburger Drawer (`mobile/src/components/AppDrawer.tsx`) includes a pinned yellow **IMPORTANT SAFETY REMINDER** box and **"Terms, Safety & Disclaimer"**, plus a top-right **"Terms & Safety"** header button across main tabs (`mobile/app/(tabs)/_layout.tsx`).
   - **Per-Product Freshness & Allergen Warnings (`mobile/app/product/[id].tsx`, `mobile/app/(tabs)/compare.tsx`):** Every product view displays `"Source: [data_source] • Last verified: [date] — Always cross-check physical label for latest ingredients/allergens."`
4. **Action Item Before Submitting to Production:**
   - Host a simple public **Privacy Policy URL** (for example via GitHub Pages or a static page in `jayanthananthakrishnan-a11y/RankWise`, generated at `docs/privacy-policy.html`) explicitly stating that `RankWise` collects no personal data, stores search history & terms acceptance strictly locally via `AsyncStorage`, sends only anonymous food queries over HTTPS to `https://rankwise-api-11kh.onrender.com`, and serves no ads or third-party trackers.

---

## 5. Educational Demo & No-Endorsement Notice

> RankWise is created solely as an educational software development demonstration. It is not intended for large-scale commercial use, should not be used for medical, nutritional, or dietary advice, and should not be recommended by third parties as a health or buying guide. The app does not advertise for, promote, or accept sponsorship from any brand, and it holds every product and manufacturer in the highest regard. All comparisons are generated solely from publicly available nutrition data using uniform, deterministic rules for demonstration purposes only.

- **Developer / Contact Email:** Marina Devs (`devsmarina@gmail.com`)
- **Privacy Policy File:** `docs/privacy-policy.html` (Effective Date: December 22, 2026)

