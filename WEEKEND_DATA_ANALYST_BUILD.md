# FitTrack — Weekend Data Analyst Build

A focused 2-day project: ingest your real StrengthLog + MyFitnessPal data,
clean it with Python and SQL, and ship an interactive analytics dashboard.
No mobile app, no backend, no auth — just clean data work and great charts.

---

## Why This Version

The full mobile app is a 16-week project. This weekend build gets you
something you can put on your resume by Sunday night: a real end-to-end
data pipeline with your own fitness data and a live deployed dashboard.

**Resume bullet (copy this when you're done):**
> "Built an end-to-end fitness analytics pipeline in Python and SQLite,
> ingesting and cleaning workout and nutrition exports from two sources,
> wrote SQL queries to surface training trends, and deployed an interactive
> Plotly Dash dashboard identifying correlations between protein intake
> and strength progression."

---

## What You'll Build

- SQLite database with 3 tables: `workouts`, `exercises`, `nutrition`
- Python ETL scripts to clean and load StrengthLog + MyFitnessPal CSVs
- 5–8 SQL queries for key insights
- Plotly Dash dashboard with 4 charts
- Live deployed URL (Render or Railway free tier)

---

## Before You Start — Export Your Data

### StrengthLog

1. Open the app → Settings → Export Data
2. Save the CSV somewhere accessible

### MyFitnessPal

1. Go to myfitnesspal.com (desktop) → Settings → Export Data
2. Request export → download when emailed

---

## Saturday — Data Foundation (4–6 hrs)

### Morning: Setup (1 hr)

```bash
mkdir fittrack-analytics && cd fittrack-analytics
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install pandas sqlite3 plotly dash openpyxl
```

Create your project structure:

```text
fittrack-analytics/
├── data/
│   ├── raw/            # Drop your CSVs here
│   └── processed/
├── scripts/
│   ├── load_workouts.py
│   ├── load_nutrition.py
│   └── queries.py
├── db/
│   └── fittrack.db     # auto-created
├── dashboard/
│   └── app.py
└── README.md
```

### Mid-morning: Database Schema (30 min)

```python
# scripts/setup_db.py
import sqlite3

conn = sqlite3.connect("db/fittrack.db")
cursor = conn.cursor()

cursor.executescript("""
  CREATE TABLE IF NOT EXISTS workouts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        DATE NOT NULL,
    exercise    TEXT NOT NULL,
    sets        INTEGER,
    reps        INTEGER,
    weight_lbs  REAL,
    notes       TEXT
  );

  CREATE TABLE IF NOT EXISTS nutrition (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        DATE NOT NULL,
    meal        TEXT,
    food_name   TEXT,
    calories    REAL,
    protein_g   REAL,
    carbs_g     REAL,
    fat_g       REAL
  );

  CREATE TABLE IF NOT EXISTS daily_summary (
    date        DATE PRIMARY KEY,
    total_cals  REAL,
    total_protein REAL,
    total_carbs REAL,
    total_fat   REAL,
    total_volume REAL  -- sum of sets * reps * weight for the day
  );
""")

conn.commit()
conn.close()
print("Database ready.")
```

### Midday: ETL Scripts (2–3 hrs)

**Load StrengthLog data:**

```python
# scripts/load_workouts.py
import pandas as pd
import sqlite3

df = pd.read_csv("data/raw/strengthlog_export.csv")

# Inspect columns first
print(df.columns.tolist())
print(df.head())

# --- Clean ---
df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
df["date"] = pd.to_datetime(df["date"]).dt.date
df = df.dropna(subset=["date", "exercise"])
df["weight_lbs"] = pd.to_numeric(df["weight_lbs"], errors="coerce").fillna(0)
df["reps"] = pd.to_numeric(df["reps"], errors="coerce").fillna(0).astype(int)
df["sets"] = pd.to_numeric(df["sets"], errors="coerce").fillna(1).astype(int)

# --- Load ---
conn = sqlite3.connect("db/fittrack.db")
df[["date","exercise","sets","reps","weight_lbs","notes"]].to_sql(
    "workouts", conn, if_exists="append", index=False
)
conn.close()
print(f"Loaded {len(df)} workout rows.")
```

**Load MyFitnessPal data:**

```python
# scripts/load_nutrition.py
import pandas as pd
import sqlite3

df = pd.read_csv("data/raw/myfitnesspal_export.csv")
print(df.columns.tolist())

# --- Clean ---
df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
df = df.dropna(subset=["date"])

numeric_cols = ["calories", "protein_(g)", "carbohydrates_(g)", "fat_(g)"]
for col in numeric_cols:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

df = df.rename(columns={
    "protein_(g)": "protein_g",
    "carbohydrates_(g)": "carbs_g",
    "fat_(g)": "fat_g",
    "meal_name": "meal",
    "food_name": "food_name"
})

# --- Load ---
conn = sqlite3.connect("db/fittrack.db")
df[["date","meal","food_name","calories","protein_g","carbs_g","fat_g"]].to_sql(
    "nutrition", conn, if_exists="append", index=False
)
conn.close()
print(f"Loaded {len(df)} nutrition rows.")
```

### Afternoon: SQL Queries (1–2 hrs)

```python
# scripts/queries.py
import sqlite3, pandas as pd

conn = sqlite3.connect("db/fittrack.db")

# 1. Weekly training volume per exercise
weekly_volume = pd.read_sql("""
  SELECT
    exercise,
    strftime('%Y-W%W', date) AS week,
    SUM(sets * reps * weight_lbs) AS total_volume_lbs
  FROM workouts
  GROUP BY exercise, week
  ORDER BY exercise, week
""", conn)

# 2. Daily calorie totals
daily_cals = pd.read_sql("""
  SELECT date, SUM(calories) AS total_cals, SUM(protein_g) AS total_protein
  FROM nutrition
  GROUP BY date
  ORDER BY date
""", conn)

# 3. Average calories on training days vs rest days
training_vs_rest = pd.read_sql("""
  SELECT
    CASE WHEN w.date IS NOT NULL THEN 'Training Day' ELSE 'Rest Day' END AS day_type,
    ROUND(AVG(n.total_cals), 0) AS avg_calories,
    ROUND(AVG(n.total_protein), 1) AS avg_protein_g
  FROM (
    SELECT date, SUM(calories) AS total_cals, SUM(protein_g) AS total_protein
    FROM nutrition GROUP BY date
  ) n
  LEFT JOIN (SELECT DISTINCT date FROM workouts) w ON n.date = w.date
  GROUP BY day_type
""", conn)

# 4. Top exercises by max weight over time (PRs)
prs = pd.read_sql("""
  SELECT exercise, date, MAX(weight_lbs) AS pr_weight_lbs
  FROM workouts
  WHERE weight_lbs > 0
  GROUP BY exercise, date
  ORDER BY exercise, date
""", conn)

# 5. Protein target hit rate (target: 150g)
PROTEIN_TARGET = 150
protein_hit = pd.read_sql(f"""
  SELECT
    COUNT(*) AS total_days,
    SUM(CASE WHEN total_protein >= {PROTEIN_TARGET} THEN 1 ELSE 0 END) AS days_hit,
    ROUND(100.0 * SUM(CASE WHEN total_protein >= {PROTEIN_TARGET} THEN 1 ELSE 0 END) / COUNT(*), 1) AS hit_rate_pct
  FROM (
    SELECT date, SUM(protein_g) AS total_protein FROM nutrition GROUP BY date
  )
""", conn)

print("=== Training vs Rest Day Calories ===")
print(training_vs_rest)
print("\n=== Protein Target Hit Rate ===")
print(protein_hit)

conn.close()
```

---

## Sunday — Dashboard + Deploy (4–6 hrs)

### Morning: Build the Dashboard (3–4 hrs)

```python
# dashboard/app.py
import sqlite3
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import dash
from dash import dcc, html

conn = sqlite3.connect("db/fittrack.db")

# --- Load data ---
workouts = pd.read_sql("SELECT * FROM workouts", conn)
nutrition = pd.read_sql("SELECT * FROM nutrition", conn)
conn.close()

workouts["date"] = pd.to_datetime(workouts["date"])
nutrition["date"] = pd.to_datetime(nutrition["date"])

daily_cals = nutrition.groupby("date").agg(
    total_cals=("calories", "sum"),
    total_protein=("protein_g", "sum")
).reset_index()

daily_volume = workouts.assign(
    volume=workouts["sets"] * workouts["reps"] * workouts["weight_lbs"]
).groupby("date")["volume"].sum().reset_index()

# --- Charts ---

# Chart 1: Strength trend for a specific exercise
def strength_chart(exercise="Squat"):
    df = workouts[workouts["exercise"].str.lower() == exercise.lower()]
    df = df.groupby("date")["weight_lbs"].max().reset_index()
    fig = px.line(df, x="date", y="weight_lbs", title=f"{exercise} — max weight over time",
                  labels={"weight_lbs": "lbs", "date": ""})
    fig.update_traces(line_color="#1D9E75", line_width=2)
    return fig

# Chart 2: Calories vs training volume (weekly)
def combined_weekly_chart():
    merged = pd.merge(daily_cals, daily_volume, on="date", how="outer").fillna(0)
    merged["week"] = merged["date"].dt.to_period("W").apply(lambda r: r.start_time)
    weekly = merged.groupby("week").agg(
        avg_cals=("total_cals", "mean"),
        total_volume=("volume", "sum")
    ).reset_index()

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=weekly["week"], y=weekly["avg_cals"],
                         name="Avg daily calories", marker_color="#378ADD"), secondary_y=False)
    fig.add_trace(go.Scatter(x=weekly["week"], y=weekly["total_volume"],
                             name="Weekly training volume (lbs)", line=dict(color="#D85A30", width=2)),
                             secondary_y=True)
    fig.update_layout(title="Calories vs training volume — weekly")
    return fig

# Chart 3: Daily protein vs calorie intake scatter
def protein_scatter():
    fig = px.scatter(daily_cals, x="total_protein", y="total_cals",
                     title="Protein vs total calories (daily)",
                     labels={"total_protein": "Protein (g)", "total_cals": "Calories"},
                     trendline="ols")
    return fig

# Chart 4: Weekly macro breakdown
def macro_breakdown():
    nutrition["week"] = nutrition["date"].dt.to_period("W").apply(lambda r: r.start_time)
    weekly_macros = nutrition.groupby("week").agg(
        protein=("protein_g", "sum"),
        carbs=("carbs_g", "sum"),
        fat=("fat_g", "sum")
    ).reset_index()
    fig = go.Figure()
    for macro, color in [("protein", "#1D9E75"), ("carbs", "#378ADD"), ("fat", "#D85A30")]:
        fig.add_trace(go.Bar(name=macro.capitalize(), x=weekly_macros["week"],
                             y=weekly_macros[macro], marker_color=color))
    fig.update_layout(barmode="stack", title="Weekly macro breakdown (g)")
    return fig

# --- App layout ---
app = dash.Dash(__name__)

app.layout = html.Div([
    html.H1("FitTrack Analytics", style={"fontFamily": "sans-serif", "padding": "1rem 2rem"}),
    html.Div([
        dcc.Graph(figure=strength_chart("Squat")),
        dcc.Graph(figure=combined_weekly_chart()),
        dcc.Graph(figure=protein_scatter()),
        dcc.Graph(figure=macro_breakdown()),
    ], style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "1rem", "padding": "0 1rem"})
], style={"fontFamily": "sans-serif", "backgroundColor": "#f9f9f9"})

if __name__ == "__main__":
    app.run(debug=True)
```

### Afternoon: Deploy (1–2 hrs)

**Option A — Render (recommended, free)**

1. Push your project to a GitHub repo
2. Go to render.com → New Web Service → connect your repo
3. Set build command: `pip install -r requirements.txt`
4. Set start command: `gunicorn dashboard.app:server`
5. Add to your `app.py`: `server = app.server`
6. Create `requirements.txt`:

```text
dash
plotly
pandas
gunicorn
```

**Option B — Railway**

```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

---

## Findings Section (Write This for Your Portfolio)

After your dashboard is live, spend 30 minutes writing a short findings doc.
Answer these questions with your actual data:

- On days you hit your protein target, how does your training volume compare?
- What does your calorie intake look like the day before a PR vs. a normal day?
- Which day of the week do you train hardest? Eat best?
- Is there a lag between a high-calorie week and a strength increase the following week?

This is the part that makes it a data analyst project, not just a coding project.

---

## Timeline

| Time | Task |
|------|------|
| Sat morning | Setup, schema, export your data |
| Sat midday | ETL scripts, clean both CSVs |
| Sat afternoon | SQL queries, explore your data |
| Sun morning | Build the Dash dashboard |
| Sun midday | Debug, polish, write findings |
| Sun afternoon | Deploy, add to GitHub, update resume |

---

## Stack

| Tool | Purpose |
|------|---------|
| Python + Pandas | Data cleaning and ETL |
| SQLite | Local database |
| Plotly Dash | Interactive dashboard |
| Render / Railway | Free deployment |
| GitHub | Portfolio visibility |

---

## License

MIT
