# FitTrack — Full App Roadmap

This roadmap picks up where the weekend analytics project left off.
The database schema, Python ETL scripts, and Plotly charts you built
on the weekend become the foundation of the production app.

---

## What You Already Have (from the weekend)

- SQLite schema: `workouts`, `exercises`, `nutrition`, `daily_summary`
- Python ETL scripts for StrengthLog + MyFitnessPal CSV ingestion
- 5–8 SQL queries for key insights
- 4 Plotly Dash charts (strength trend, calories vs volume, macros, protein scatter)
- A live deployed URL on Render or Railway

Everything from the weekend carries forward. The app wraps a UI around it
and adds real-time logging so you don't need to export CSVs anymore.

---

## Architecture Overview

```text
Weekend build (DA layer)          App layer (added per phase)
─────────────────────────         ──────────────────────────
SQLite schema             →       Migrate to Supabase (Postgres)
Python ETL scripts        →       REST API (FastAPI) wrapping same logic
Plotly Dash charts        →       React Native screens consuming the API
SQL insight queries       →       Background jobs + push summary cards
```

---

## Phase 1 — Harden the Backend (Weeks 1–3)

Take your weekend SQLite scripts and turn them into a real API.

### Tasks

- [ ] Migrate SQLite to Supabase (Postgres) — schema is identical, just swap the connection string
- [ ] Wrap your Python scripts in FastAPI endpoints:
  - `POST /workouts` — log a set
  - `POST /nutrition` — log a meal
  - `GET /summary/daily` — today's calories + volume
  - `GET /progress/{exercise}` — strength trend data (reuse your Plotly query)
  - `GET /insights/weekly` — reuse your training vs rest day SQL
- [ ] Add basic JWT auth (FastAPI + Supabase Auth)
- [ ] Write tests for each endpoint (pytest)
- [ ] Deploy API to Render (same account as your weekend dashboard)

### Stack additions

| Added | Purpose |
|-------|---------|
| FastAPI | API framework |
| Supabase | Managed Postgres + Auth |
| pytest | API testing |

### Reuse from weekend

Your SQL queries map 1:1 to API endpoints. `queries.py` becomes your query layer —
just swap `sqlite3.connect()` for a Supabase client.

---

## Phase 2 — Mobile Shell (Weeks 4–6)

Build the React Native app that calls your API.

### Tasks

- [ ] Expo project setup with TypeScript
- [ ] Auth screens: sign up, log in (calls Supabase Auth via API)
- [ ] Home screen: today's summary card (calories in, training volume, protein %)
- [ ] Workout logger screen: pick exercise → log sets/reps/weight → `POST /workouts`
- [ ] Nutrition logger screen: search food → log entry → `POST /nutrition`
- [ ] Bottom tab navigation: Home / Workout / Nutrition / Progress

### Stack additions

| Added | Purpose |
|-------|---------|
| React Native (Expo) | Mobile framework |
| Zustand | Client state |
| React Navigation | Screen routing |
| Axios | API calls |

### Reuse from weekend

The home screen summary card pulls from `GET /summary/daily` —
the same SQL aggregation you wrote Saturday afternoon.

---

## Phase 3 — Progress Screens (Weeks 7–9)

Port your Plotly Dash charts into the mobile app.

### Tasks

- [ ] Progress tab with 4 charts (same data as weekend dashboard):
  - Strength trend per exercise (line chart — Victory Native)
  - Calorie intake vs training volume (dual axis, weekly)
  - Macro breakdown (stacked bar, weekly)
  - Protein vs calories scatter
- [ ] Exercise picker: select any exercise to view its strength curve
- [ ] Date range filter: 4 weeks / 3 months / all time
- [ ] PR badges: highlight personal records on the strength chart
- [ ] Keep your Dash dashboard live — link to it from the app's web view for desktop use

### Stack additions

| Added | Purpose |
|-------|---------|
| Victory Native | Mobile charting |
| date-fns | Date range helpers |

### Reuse from weekend

Every chart is a direct port. Your SQL stays identical — just the rendering
layer changes from Plotly to Victory Native.

---

## Phase 4 — Smart Logging (Weeks 10–12)

Make logging faster and smarter.

### Tasks

- [ ] Workout templates: save a session and replay it (pre-fills sets/reps from last time)
- [ ] Progressive overload suggestions: "Last week you did 175 lbs × 5. Try 180 lbs today."
  (query your workouts table for the last session of each exercise)
- [ ] Barcode scanner for food logging (expo-barcode-scanner → Open Food Facts API)
- [ ] Quick-add meals: save and reuse frequent meals
- [ ] Rest timer with haptic feedback between sets

### Stack additions

| Added | Purpose |
|-------|---------|
| expo-barcode-scanner | Food barcode lookup |
| Open Food Facts API | Free food database |
| expo-haptics | Rest timer feedback |

### Reuse from weekend

Progressive overload logic is a SQL query you can write right now:
`SELECT weight_lbs, reps FROM workouts WHERE exercise = ? ORDER BY date DESC LIMIT 1`

---

## Phase 5 — Polish + Launch (Weeks 13–16)

### Tasks

- [ ] Onboarding flow: set calorie goal, protein target, training days per week
- [ ] Push notifications: daily log reminder, weekly summary
- [ ] Dark mode
- [ ] Offline support: queue logs locally when no network, sync on reconnect
- [ ] App Store + Google Play submission
- [ ] Error tracking (Sentry)
- [ ] Analytics (PostHog or Mixpanel — free tier)

---

## Stretch Goals (Post-Launch)

- Apple Health / Google Fit sync (bi-directional)
- AI meal suggestions: "You have 40g protein left today — here are 3 meals that fit"
  (call Claude API with remaining macros as context)
- Coach mode: assign workouts to a client, view their progress dashboard
- Export to CSV (reuse your weekend ETL scripts in reverse)
- Web app version (your Dash dashboard is already halfway there)

---

## Full Timeline

| Phase | Weeks | What you build |
|-------|-------|---------------|
| Weekend | 0 | SQLite + ETL + Dash dashboard |
| 1 | 1–3 | FastAPI + Supabase migration |
| 2 | 4–6 | Mobile shell + auth + logging screens |
| 3 | 7–9 | Progress charts (port from Plotly) |
| 4 | 10–12 | Smart logging, templates, barcode |
| 5 | 13–16 | Polish, dark mode, App Store |

---

## Final Stack

| Layer | Tool |
|-------|------|
| Database | Supabase (Postgres) |
| API | FastAPI (Python) |
| Mobile | React Native (Expo) |
| Charts (mobile) | Victory Native |
| Charts (web/portfolio) | Plotly Dash (your weekend build) |
| State | Zustand |
| Auth | Supabase Auth |
| Food data | Open Food Facts API |
| Deploy (API) | Render |
| Deploy (mobile) | App Store + Google Play |
| Error tracking | Sentry |

---

## File Structure

```text
fittrack/
├── backend/                    # FastAPI (evolved from weekend scripts)
│   ├── main.py
│   ├── routers/
│   │   ├── workouts.py
│   │   ├── nutrition.py
│   │   └── insights.py         # your weekend SQL queries live here
│   ├── db/
│   │   └── supabase.py
│   └── tests/
├── mobile/                     # React Native (Expo)
│   ├── app/
│   │   ├── (auth)/
│   │   ├── (tabs)/
│   │   │   ├── home.tsx
│   │   │   ├── workout.tsx
│   │   │   ├── nutrition.tsx
│   │   │   └── progress.tsx    # your 4 weekend charts, ported
│   │   └── _layout.tsx
│   ├── components/
│   └── store/
├── dashboard/                  # Your weekend Dash app (keep it live)
│   └── app.py
├── scripts/                    # Your weekend ETL scripts (keep them)
│   ├── load_workouts.py
│   ├── load_nutrition.py
│   └── queries.py
└── README.md
```

---

## Getting Started (Phase 1)

```bash
# Clone your weekend project
cd fittrack-analytics

# Add backend folder
mkdir backend && cd backend
pip install fastapi uvicorn supabase python-jose

# Run the API
uvicorn main:app --reload
```

---

## License

MIT
