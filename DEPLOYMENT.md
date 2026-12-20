# Rankwise — $0/Month Cloud Deployment Runbook

Deploy Rankwise's complete stack (**Supabase PostgreSQL**, **Render FastAPI**, and **Expo / Google Play Store**) at **$0/month** with **zero external LLM API keys or token quotas**.

---

## 1. Create a Free Supabase Project (`PostgreSQL + pg_trgm`)

1. Sign in at [supabase.com](https://supabase.com) and click **New Project** (choose **Mumbai `ap-south-1`** or **Singapore `ap-southeast-1`** for lowest latency in India).
2. Save your database password securely.
3. Wait ~2 minutes for provisioning, then open **Connect** (top bar) → **Connection String** → select **Transaction pooler** (port **`6543`**).
4. Copy the URI and replace `[YOUR-PASSWORD]` with your database password:
   ```text
   postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres
   ```
   > **Note:** Rankwise's `config.py` and `database.py` automatically convert `postgresql://` to `postgresql+asyncpg://` and disable `asyncpg` prepared-statement caching (`statement_cache_size=0`) whenever `:6543` / `pooler.supabase.com` is detected.

---

## 2. Bootstrap Supabase Database From Local PowerShell (Run Once)

Run [bootstrap_cloud_db.py](file:///C:/Users/akris/OneDrive/Desktop/RANKWISE/backend/scripts/bootstrap_cloud_db.py) once from your local machine to enable `pg_trgm`, create all tables and GIN trigram search indexes, seed the 29 curated Indian products, import ~700+ Open Food Facts India records with `search_tags`, and ingest all 12 FSSAI/ICMR-NIN/WHO scientific insight chunks:

```powershell
cd C:\Users\akris\OneDrive\Desktop\RANKWISE\backend

$env:DATABASE_URL="postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres"

.\.venv\Scripts\python.exe -m scripts.bootstrap_cloud_db
```

Verify the final summary prints:
- `Database Dialect   : postgresql`
- `pg_trgm Enabled    : True`
- `Total Products     : ~500-700+` across all 8 Indian categories
- `Insight Chunks     : 12`

*(Re-running this command at any time is safe and idempotent.)*

---

## 3. Push to GitHub (`jayanthananthakrishnan-a11y`) & Deploy on Render

### 3.1 Push Repository to GitHub
Verify `.gitignore` excludes `.env`, `*.db`, `.venv/`, `node_modules/`, and `mobile/expo-qr.png`, then push:

```powershell
cd C:\Users\akris\OneDrive\Desktop\RANKWISE

git init
git status   # Confirm no .env, *.db, or .venv files appear
git add .
git commit -m "Rankwise MVP: deterministic 8-category food intelligence, fuzzy search & Expo app"
git branch -M main
git remote add origin https://github.com/jayanthananthakrishnan-a11y/rankwise.git
git push -u origin main
```

### 3.2 Deploy FastAPI on Render Free Tier
1. Sign in at [dashboard.render.com](https://dashboard.render.com) with GitHub.
2. Click **New +** → **Blueprint** (or **Web Service**) and select `jayanthananthakrishnan-a11y/rankwise`.
3. Render automatically reads [render.yaml](file:///C:/Users/akris/OneDrive/Desktop/RANKWISE/render.yaml):
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
4. Add the environment variables in Render's **Environment** tab:
   - `DATABASE_URL` = your Supabase Transaction Pooler URI (`:6543`)
   - `ALLOWED_ORIGINS` = `*` (or your deployed Expo Web domain)
5. Deploy and verify `https://<your-service>.onrender.com/health` returns `200 OK` with `"database": "connected"` and `"engine_mode": "deterministic"`.
   - **Automatic Startup Category & Tag Hygiene:** On service boot, FastAPI `lifespan` runs `recategorize_and_refresh` (`app/services/catalog_maintenance.py`), idempotently verifying product categories, rescoring any moved items, and refreshing `search_tags` in Supabase PostgreSQL. You can also run `python -m scripts.recategorize_products` manually against any database.

---

## 4. Prevent Free-Tier Sleep With UptimeRobot (14-Minute Ping)

Render's free web service spins down after 15 minutes of inactivity, and Supabase pauses free projects after 7 days of inactivity.
1. Create a free account at [uptimerobot.com](https://uptimerobot.com).
2. Click **Add New Monitor**:
   - **Monitor Type:** `HTTP(s)`
   - **URL:** `https://<your-service>.onrender.com/health`
   - **Monitoring Interval:** `14 minutes` (or `5` / `10` minutes on the free plan)
3. Because `/health` runs `SELECT 1` on PostgreSQL, every ping keeps both Render and Supabase warm.

---

## 5. Connect the Expo Mobile App & Build for Google Play Store

1. Update `mobile/.env` to point to your Render HTTPS endpoint:
   ```env
   EXPO_PUBLIC_API_URL=https://<your-service>.onrender.com
   ```
2. Test immediately with **Expo Go** or **Expo Web**:
   ```powershell
   cd C:\Users\akris\OneDrive\Desktop\RANKWISE\mobile
   npx expo start --clear
   ```
3. Build a standalone Android preview APK or Google Play Store AAB using EAS:
   ```powershell
   npm install -g eas-cli
   eas login
   eas build --platform android --profile preview       # APK for direct testing
   eas build --platform android --profile production    # AAB for Google Play Console
   ```
