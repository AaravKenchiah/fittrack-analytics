import base64
import io
import sqlite3
from pathlib import Path

import dash
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, dash_table, no_update


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "fittrack.db"

ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "high": 1.725,
}

GOAL_ADJUSTMENTS = {
    "cut": -350,
    "maintain": 0,
    "bulk": 250,
}


def db_connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def calculate_targets(age: int, sex: str, height_in: float, weight_lbs: float, activity_level: str, goal: str) -> dict:
    height_cm = height_in * 2.54
    weight_kg = weight_lbs * 0.453592
    base = 5 if sex == "male" else -161
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + base
    tdee = bmr * ACTIVITY_FACTORS.get(activity_level, 1.55)
    calories = max(1400, round(tdee + GOAL_ADJUSTMENTS.get(goal, 0)))

    protein_per_lb = 1.0 if goal == "bulk" else 0.9
    fat_per_lb = 0.35 if goal == "bulk" else 0.30
    protein_g = round(weight_lbs * protein_per_lb)
    fat_g = round(weight_lbs * fat_per_lb)
    remaining_cals = max(0, calories - (protein_g * 4 + fat_g * 9))
    carbs_g = round(remaining_cals / 4)

    return {
        "calories": calories,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g,
    }


def get_df(query: str, params: tuple = ()) -> pd.DataFrame:
    with db_connect() as conn:
        return pd.read_sql(query, conn, params=params)


def execute(query: str, params: tuple = ()) -> None:
    with db_connect() as conn:
        conn.execute(query, params)
        conn.commit()


def fetch_profile() -> dict:
    with db_connect() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
    return dict(row)


def workout_summary() -> pd.DataFrame:
    return get_df(
        """
        SELECT
            workout_date AS date,
            exercise,
            COUNT(*) AS sets_logged,
            SUM(reps) AS total_reps,
            SUM(volume_lbs) AS total_volume
        FROM workouts
        GROUP BY workout_date, exercise
        ORDER BY workout_date
        """
    )


def daily_nutrition() -> pd.DataFrame:
    return get_df(
        """
        SELECT
            log_date AS date,
            SUM(calories) AS calories,
            SUM(protein_g) AS protein_g,
            SUM(carbs_g) AS carbs_g,
            SUM(fat_g) AS fat_g
        FROM nutrition_logs
        GROUP BY log_date
        ORDER BY log_date
        """
    )


def recent_logs() -> pd.DataFrame:
    logs = get_df(
        """
        SELECT log_date, meal, food_name, servings, calories, protein_g, carbs_g, fat_g
        FROM nutrition_logs
        ORDER BY log_date DESC, id DESC
        LIMIT 15
        """
    )
    if not logs.empty:
        logs["log_date"] = pd.to_datetime(logs["log_date"]).dt.strftime("%b %d, %Y")
    return logs


def food_options() -> list[dict]:
    foods = get_df("SELECT id, description FROM foods ORDER BY description")
    return [{"label": row.description, "value": int(row.id)} for row in foods.itertuples()]


def format_display_date(value: str | pd.Timestamp | None) -> str:
    if value is None or value == "":
        return "No date"
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return str(value)
    return timestamp.strftime("%b %d, %Y")


def format_week_label(value: str | pd.Timestamp) -> str:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return str(value)
    week_end = timestamp + pd.Timedelta(days=6)
    return f"{timestamp.strftime('%b %d')} - {week_end.strftime('%b %d')}"


def chart_layout(title: str, theme: str = "light") -> dict:
    is_dark = theme == "dark"
    paper_bg = "#101828" if is_dark else "#ffffff"
    grid = "rgba(148, 163, 184, 0.16)" if is_dark else "rgba(15, 23, 42, 0.08)"
    text = "#f8fafc" if is_dark else "#101828"
    axis = "#94a3b8" if is_dark else "#667085"
    return dict(
        title=title,
        paper_bgcolor=paper_bg,
        plot_bgcolor=paper_bg,
        font=dict(color=text, family="Inter, DM Sans, sans-serif"),
        margin=dict(l=20, r=20, t=56, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=axis), title_font=dict(color=axis)),
        yaxis=dict(gridcolor=grid, zeroline=False, tickfont=dict(color=axis), title_font=dict(color=axis)),
    )


def exercise_options() -> list[dict]:
    workouts = get_df(
        """
        SELECT exercise, COUNT(*) AS set_count
        FROM workouts
        GROUP BY exercise
        ORDER BY set_count DESC, exercise ASC
        """
    )
    return [{"label": row.exercise, "value": row.exercise} for row in workouts.itertuples()]


def exercise_chart(selected_exercise: str | None = None, theme: str = "light") -> go.Figure:
    workouts = get_df(
        """
        SELECT workout_date AS date, exercise, MAX(weight_lbs) AS top_set
        FROM workouts
        WHERE weight_lbs > 0
        GROUP BY workout_date, exercise
        ORDER BY workout_date
        """
    )
    if workouts.empty:
        return go.Figure().update_layout(**chart_layout("No workout data loaded yet", theme))

    default_exercise = workouts.groupby("exercise")["date"].count().sort_values(ascending=False).index[0]
    exercise = selected_exercise or default_exercise
    filtered = workouts[workouts["exercise"] == exercise].copy()
    filtered["date"] = pd.to_datetime(filtered["date"])
    filtered["running_pr"] = filtered["top_set"].cummax()
    prs = filtered[filtered["top_set"] == filtered["running_pr"]]

    fig = px.line(
        filtered,
        x="date",
        y="top_set",
        markers=True,
        title=f"{exercise} top set trend",
        labels={"top_set": "Top set (lbs)", "date": ""},
    )
    fig.update_traces(line=dict(color="#22c38e" if theme == "dark" else "#1D9E75", width=3), marker=dict(size=7, color="#22c38e" if theme == "dark" else "#1D9E75"))
    fig.add_scatter(
        x=prs["date"],
        y=prs["top_set"],
        mode="markers",
        name="PR",
        marker=dict(size=11, color="#ff7f50", line=dict(width=2, color="#ffffff" if theme == "light" else "#101828")),
    )
    fig.update_layout(**chart_layout(f"{exercise} top set trend", theme))
    fig.update_xaxes(tickformat="%b %d")
    return fig


def volume_chart(theme: str = "light") -> go.Figure:
    volume = get_df(
        """
        SELECT workout_date AS date, SUM(volume_lbs) AS total_volume
        FROM workouts
        GROUP BY workout_date
        ORDER BY workout_date
        """
    )
    nutrition = daily_nutrition()
    if volume.empty:
        return go.Figure().update_layout(**chart_layout("No workout data loaded yet", theme))

    merged = volume.merge(nutrition, on="date", how="left").fillna(0)
    merged["week_start"] = pd.to_datetime(merged["date"]).dt.to_period("W").apply(lambda period: period.start_time)
    weekly = merged.groupby("week_start", as_index=False).agg(
        total_volume=("total_volume", "sum"),
        avg_calories=("calories", "mean"),
    )
    weekly["week_label"] = weekly["week_start"].apply(format_week_label)
    line_color = "#cbd5e1" if theme == "dark" else "#344054"
    fig = go.Figure()
    fig.add_bar(x=weekly["week_label"], y=weekly["avg_calories"], name="Avg calories", marker_color="#1D9E75")
    fig.add_scatter(
        x=weekly["week_label"],
        y=weekly["total_volume"],
        name="Volume",
        yaxis="y2",
        mode="lines+markers",
        line=dict(color=line_color, width=3),
        marker=dict(size=7, color=line_color),
    )
    fig.update_layout(**chart_layout("Calories vs training volume", theme))
    fig.update_layout(yaxis=dict(title="Calories", gridcolor="rgba(148, 163, 184, 0.16)" if theme == "dark" else "rgba(15, 23, 42, 0.08)", zeroline=False))
    fig.update_layout(yaxis2=dict(title="Volume (lbs)", overlaying="y", side="right", tickfont=dict(color="#94a3b8" if theme == "dark" else "#667085"), title_font=dict(color="#94a3b8" if theme == "dark" else "#667085")))
    fig.update_xaxes(tickangle=-35)
    return fig


def macro_chart(theme: str = "light") -> go.Figure:
    nutrition = daily_nutrition()
    if nutrition.empty:
        return go.Figure().update_layout(**chart_layout("No nutrition logs yet", theme))

    nutrition["week_start"] = pd.to_datetime(nutrition["date"]).dt.to_period("W").apply(lambda period: period.start_time)
    weekly = nutrition.groupby("week_start", as_index=False).agg(
        protein_g=("protein_g", "sum"),
        carbs_g=("carbs_g", "sum"),
        fat_g=("fat_g", "sum"),
    )
    weekly["week_label"] = weekly["week_start"].apply(format_week_label)
    fig = go.Figure()
    for macro, color in [("protein_g", "#0f766e"), ("carbs_g", "#2563eb"), ("fat_g", "#ea580c")]:
        fig.add_bar(x=weekly["week_label"], y=weekly[macro], name=macro.replace("_g", "").title(), marker_color=color)
    fig.update_layout(**chart_layout("Weekly macro totals", theme), barmode="stack")
    fig.update_xaxes(tickangle=-30)
    return fig


def target_vs_actual_chart(theme: str = "light") -> go.Figure:
    profile = fetch_profile()
    nutrition = daily_nutrition()
    if nutrition.empty:
        return go.Figure().update_layout(**chart_layout("No nutrition logs yet", theme))

    targets = {
        "Calories": profile["target_calories"],
        "Protein": profile["target_protein_g"],
        "Carbs": profile["target_carbs_g"],
        "Fat": profile["target_fat_g"],
    }
    latest = nutrition.iloc[-1]
    actuals = {
        "Calories": latest["calories"],
        "Protein": latest["protein_g"],
        "Carbs": latest["carbs_g"],
        "Fat": latest["fat_g"],
    }
    fig = go.Figure()
    fig.add_bar(x=list(targets.keys()), y=list(targets.values()), name="Target", marker_color="#1D9E75")
    fig.add_bar(x=list(actuals.keys()), y=list(actuals.values()), name="Latest logged day", marker_color="#ff7f50")
    fig.update_layout(**chart_layout("Targets vs latest logged day", theme), barmode="group")
    return fig


def nutrition_progress_cards() -> list:
    profile = fetch_profile()
    nutrition = daily_nutrition()
    if nutrition.empty:
        current = {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}
    else:
        current = nutrition.iloc[-1].to_dict()

    items = [
        ("Calories", current["calories"], profile["target_calories"]),
        ("Protein", current["protein_g"], profile["target_protein_g"]),
        ("Carbs", current["carbs_g"], profile["target_carbs_g"]),
        ("Fat", current["fat_g"], profile["target_fat_g"]),
    ]

    cards = []
    for label, actual, target in items:
        over_target = actual > target
        cards.append(
            html.Div(
                [
                    html.Div(label.upper(), className="stat-label"),
                    html.Div(f"{actual:.0f} / {target:.0f}", className="stat-value"),
                    html.Div(
                        "Over target" if over_target else "On track",
                        className="stat-trend stat-trend-warn" if over_target else "stat-trend",
                    ),
                ],
                className="stat-card",
            )
        )
    return cards


def dashboard_highlights() -> list:
    nutrition = daily_nutrition()
    workouts = get_df(
        """
        SELECT workout_date, COUNT(DISTINCT exercise) AS exercise_count, SUM(volume_lbs) AS volume_lbs
        FROM workouts
        GROUP BY workout_date
        ORDER BY workout_date
        """
    )

    today = pd.Timestamp.today().normalize()
    week_start = today - pd.to_timedelta(today.weekday(), unit="D")

    this_week_workouts = 0
    this_week_volume = 0
    workout_streak = 0
    avg_protein = 0

    if not workouts.empty:
        workouts["workout_date"] = pd.to_datetime(workouts["workout_date"])
        this_week = workouts[workouts["workout_date"] >= week_start]
        this_week_workouts = int(len(this_week))
        this_week_volume = float(this_week["volume_lbs"].sum())

        unique_days = sorted(workouts["workout_date"].dt.normalize().unique(), reverse=True)
        streak_date = today
        for workout_day in unique_days:
            if pd.Timestamp(workout_day) <= streak_date:
                workout_streak += 1
                streak_date = pd.Timestamp(workout_day) - pd.Timedelta(days=1)
            else:
                break

    if not nutrition.empty:
        nutrition["date"] = pd.to_datetime(nutrition["date"])
        avg_protein = float(nutrition[nutrition["date"] >= week_start]["protein_g"].mean() or 0)

    items = [
        ("Workouts this week", str(this_week_workouts), "sessions logged"),
        ("Weekly volume", f"{this_week_volume:,.0f}", "lbs moved"),
        ("Workout streak", str(workout_streak), "days with training history"),
        ("Avg protein this week", f"{avg_protein:.0f}g", "daily average"),
    ]
    return [
        html.Div(
            [
                html.Div(label, className="mini-stat-label"),
                html.Div(value, className="mini-stat-value"),
                html.Div(note, className="mini-stat-note"),
            ],
            className="mini-stat",
        )
        for label, value, note in items
    ]


def recent_activity_items() -> list:
    recent_workouts = get_df(
        """
        SELECT workout_date, workout_name, COUNT(*) AS sets_logged, SUM(volume_lbs) AS volume_lbs
        FROM workouts
        GROUP BY workout_date, workout_name
        ORDER BY workout_date DESC
        LIMIT 4
        """
    )
    if recent_workouts.empty:
        return [html.Div("No workout history yet.", className="timeline-empty")]

    items = []
    for row in recent_workouts.itertuples():
        items.append(
            html.Div(
                [
                    html.Div(format_display_date(row.workout_date), className="timeline-date"),
                    html.Div(
                        [
                            html.Div(row.workout_name, className="timeline-title"),
                            html.Div(f"{row.sets_logged} sets logged • {row.volume_lbs:,.0f} lbs volume", className="timeline-copy"),
                        ],
                        className="timeline-body",
                    ),
                ],
                className="timeline-item",
            )
        )
    return items


def snapshot_content() -> list:
    nutrition = daily_nutrition()
    workouts = get_df(
        """
        SELECT workout_date AS date, COUNT(DISTINCT exercise) AS exercises, SUM(volume_lbs) AS volume
        FROM workouts
        GROUP BY workout_date
        ORDER BY workout_date DESC
        LIMIT 1
        """
    )
    if nutrition.empty:
        latest_nutrition = {"date": "No logs yet", "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}
    else:
        latest_nutrition = nutrition.iloc[-1].to_dict()

    workout_text = "No workout snapshot yet."
    if not workouts.empty:
        row = workouts.iloc[0]
        workout_text = (
            f"Latest workout day: {format_display_date(row['date'])} with "
            f"{int(row['exercises'])} exercises and {row['volume']:.0f} lbs of volume."
        )

    latest_nutrition_date = (
        format_display_date(latest_nutrition["date"])
        if latest_nutrition["date"] != "No logs yet"
        else "No logs yet"
    )

    return [
        html.Div("Today's Snapshot", className="section-eyebrow"),
        html.H2("Quick read on where you stand right now", className="section-title"),
        html.P(
            f"Latest nutrition day {latest_nutrition_date}: "
            f"{latest_nutrition['calories']:.0f} calories, {latest_nutrition['protein_g']:.0f}g protein, "
            f"{latest_nutrition['carbs_g']:.0f}g carbs, {latest_nutrition['fat_g']:.0f}g fat.",
            className="section-copy",
        ),
        html.P(workout_text, className="section-copy muted"),
    ]


def nav_button(tab_id: str, icon: str, label: str) -> html.Button:
    return html.Button(
        [html.Span(icon, className="nav-icon"), html.Span(label, className="nav-label")],
        id=f"nav-{tab_id}",
        n_clicks=0,
        className="nav-btn",
    )


profile = fetch_profile()
default_theme = "dark"

app = dash.Dash(
    __name__,
    external_stylesheets=[
        "https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700;800&family=Inter:wght@400;500;600;700;800&display=swap"
    ],
)
server = app.server

app.layout = html.Div(
    [
        html.Div(
            [
                html.Div(
                    [
                        html.Div("FitTrack", className="brand-mark"),
                        html.Div(
                            [
                                html.Div("FitTrack Analytics", className="brand-title"),
                                html.Div("StrengthLog-inspired training and nutrition dashboard", className="brand-copy"),
                            ]
                        ),
                    ],
                    className="brand-row",
                ),
                html.Div(
                    [
                        nav_button("dashboard", "◫", "Dashboard"),
                        nav_button("nutrition", "◌", "Nutrition"),
                        nav_button("workouts", "△", "Workouts"),
                        nav_button("analytics", "◧", "Analytics"),
                        nav_button("settings", "⚙", "Settings"),
                    ],
                    className="sidebar-nav",
                ),
            ],
            className="sidebar",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div("Dashboard", className="page-kicker"),
                                html.H1("Today at a glance", className="page-title"),
                                html.P(
                                    "A cleaner command center for calories, macros, lifting trends, and goals.",
                                    className="page-subtitle",
                                ),
                            ],
                            className="page-header",
                        ),
                        dcc.Store(id="active-tab", data="dashboard"),
                        dcc.Store(id="refresh-token", data=0),
                        dcc.Store(id="theme-mode", data=default_theme),
                    ],
                    className="header-shell",
                ),
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Div(id="profile-stats", className="stats-grid", children=nutrition_progress_cards()),
                                        html.Div(id="dashboard-snapshot", className="panel snapshot-panel", children=snapshot_content()),
                                        html.Div(
                                            [
                                                html.Div(
                                                    [
                                                        html.Div("Weekly Highlights", className="panel-title"),
                                                        html.Div(id="dashboard-highlights", className="mini-stats-grid", children=dashboard_highlights()),
                                                    ],
                                                    className="panel",
                                                ),
                                                html.Div(
                                                    [
                                                        html.Div("Recent Workouts", className="panel-title"),
                                                        html.Div(id="recent-activity", className="timeline-list", children=recent_activity_items()),
                                                    ],
                                                    className="panel",
                                                ),
                                            ],
                                            className="two-col",
                                        ),
                                    ],
                                    id="tab-dashboard",
                                    className="tab-panel",
                                ),
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Div("Nutrition", className="section-eyebrow"),
                                                html.H2("Log meals and import food history", className="section-title"),
                                                html.P(
                                                    "Search the local food catalog, add servings, or bulk-upload a CSV when you have one.",
                                                    className="section-copy",
                                                ),
                                            ],
                                            className="panel intro-panel",
                                        ),
                                        html.Div(
                                            [
                                                html.Div(
                                                    [
                                                        html.Div("Food Logger", className="panel-title"),
                                                        dcc.Dropdown(id="food-id", options=food_options(), placeholder="Search foods"),
                                                        html.Div(
                                                            [
                                                                dcc.Input(id="servings", type="number", value=1, min=0.25, step=0.25, placeholder="Servings"),
                                                                dcc.Dropdown(
                                                                    id="meal",
                                                                    options=[
                                                                        {"label": "Breakfast", "value": "Breakfast"},
                                                                        {"label": "Lunch", "value": "Lunch"},
                                                                        {"label": "Dinner", "value": "Dinner"},
                                                                        {"label": "Snack", "value": "Snack"},
                                                                    ],
                                                                    value="Lunch",
                                                                    clearable=False,
                                                                ),
                                                                dcc.DatePickerSingle(id="log-date", date=pd.Timestamp.today().date()),
                                                                html.Button("Log Food", id="log-food", n_clicks=0, className="primary-btn"),
                                                            ],
                                                            className="form-grid nutrition-grid",
                                                        ),
                                                        html.Div(id="food-message", className="callout"),
                                                    ],
                                                    className="panel",
                                                ),
                                                html.Div(
                                                    [
                                                        html.Div("Bulk CSV Upload", className="panel-title"),
                                                        dcc.Upload(
                                                            id="upload-nutrition",
                                                            children=html.Div(["Drop a CSV here or ", html.Span("browse")]),
                                                            className="upload-box",
                                                            multiple=False,
                                                        ),
                                                        html.Div(
                                                            "Expected columns: date, meal, food_name, servings, calories, protein_g, carbs_g, fat_g",
                                                            className="subtle",
                                                        ),
                                                        html.Div(id="upload-message", className="callout"),
                                                    ],
                                                    className="panel",
                                                ),
                                            ],
                                            className="two-col",
                                        ),
                                        html.Div(
                                            [
                                                html.H2("Recent Nutrition Logs"),
                                                dash_table.DataTable(
                                                    id="logs-table",
                                                    columns=[{"name": col.replace("_", " ").title(), "id": col} for col in recent_logs().columns],
                                                    data=recent_logs().to_dict("records"),
                                                    style_table={"overflowX": "auto"},
                                                    style_cell={"textAlign": "left", "padding": "12px", "fontFamily": "Inter, sans-serif"},
                                                    style_header={"backgroundColor": "#f2f4f7", "fontWeight": "700", "border": "0"},
                                                    style_data={"backgroundColor": "#ffffff", "border": "0"},
                                                ),
                                            ],
                                            className="panel",
                                        ),
                                    ],
                                    id="tab-nutrition",
                                    className="tab-panel",
                                    style={"display": "none"},
                                ),
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Div("Workouts", className="section-eyebrow"),
                                                html.H2("Track top sets and PR moments", className="section-title"),
                                                html.P(
                                                    "Choose an exercise and follow its top set progression with PR markers highlighted.",
                                                    className="section-copy",
                                                ),
                                            ],
                                            className="panel intro-panel",
                                        ),
                                        html.Div(
                                            [
                                                html.Div(
                                                    [
                                                        html.Div("Exercise", className="input-label"),
                                                        dcc.Dropdown(
                                                            id="exercise-filter",
                                                            options=exercise_options(),
                                                            value=exercise_options()[0]["value"] if exercise_options() else None,
                                                            clearable=False,
                                                        ),
                                                    ],
                                                    className="exercise-picker",
                                                ),
                                                dcc.Graph(id="exercise-chart", figure=exercise_chart()),
                                            ],
                                            className="panel",
                                        ),
                                    ],
                                    id="tab-workouts",
                                    className="tab-panel",
                                    style={"display": "none"},
                                ),
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Div("Analytics", className="section-eyebrow"),
                                                html.H2("See nutrition and training together", className="section-title"),
                                                html.P(
                                                    "Monitor whether calories, macro patterns, and output in the gym are moving in the same direction.",
                                                    className="section-copy",
                                                ),
                                            ],
                                            className="panel intro-panel",
                                        ),
                                        html.Div(
                                            [
                                                dcc.Graph(id="volume-chart", figure=volume_chart()),
                                                dcc.Graph(id="macro-chart", figure=macro_chart()),
                                                dcc.Graph(id="target-chart", figure=target_vs_actual_chart()),
                                            ],
                                            className="charts-grid analytics-grid",
                                        ),
                                    ],
                                    id="tab-analytics",
                                    className="tab-panel",
                                    style={"display": "none"},
                                ),
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Div("Settings", className="section-eyebrow"),
                                                html.H2("Tune calories and macro targets", className="section-title"),
                                                html.P(
                                                    "Update body metrics, training activity, and bulk or cut goals. Targets recalculate when you save.",
                                                    className="section-copy",
                                                ),
                                            ],
                                            className="panel intro-panel",
                                        ),
                                        html.Div(
                                            [
                                                html.Div(
                                                    [
                                                        html.Div("Goal Setup", className="panel-title"),
                                                        html.Div(
                                                            [
                                                                html.Div("Theme", className="input-label"),
                                                                html.Button("Toggle dark mode", id="theme-toggle", n_clicks=0, className="secondary-btn"),
                                                            ],
                                                            className="theme-toggle-row",
                                                        ),
                                                        html.Div(
                                                            [
                                                                dcc.Input(id="age", type="number", placeholder="Age", value=profile["age"]),
                                                                dcc.Dropdown(
                                                                    id="sex",
                                                                    options=[
                                                                        {"label": "Male", "value": "male"},
                                                                        {"label": "Female", "value": "female"},
                                                                    ],
                                                                    value=profile["sex"],
                                                                    clearable=False,
                                                                ),
                                                                dcc.Input(id="height_in", type="number", placeholder="Height (in)", value=profile["height_in"]),
                                                                dcc.Input(id="weight_lbs", type="number", placeholder="Weight (lbs)", value=profile["weight_lbs"]),
                                                                dcc.Dropdown(
                                                                    id="activity_level",
                                                                    options=[
                                                                        {"label": "Sedentary", "value": "sedentary"},
                                                                        {"label": "Lightly active", "value": "light"},
                                                                        {"label": "Moderately active", "value": "moderate"},
                                                                        {"label": "Very active", "value": "high"},
                                                                    ],
                                                                    value=profile["activity_level"],
                                                                    clearable=False,
                                                                ),
                                                                dcc.Dropdown(
                                                                    id="goal",
                                                                    options=[
                                                                        {"label": "Cut", "value": "cut"},
                                                                        {"label": "Maintain", "value": "maintain"},
                                                                        {"label": "Bulk", "value": "bulk"},
                                                                    ],
                                                                    value=profile["goal"],
                                                                    clearable=False,
                                                                ),
                                                                dcc.Input(
                                                                    id="target-calories-display",
                                                                    type="number",
                                                                    value=profile["target_calories"],
                                                                    disabled=True,
                                                                ),
                                                                dcc.Input(
                                                                    id="target-protein-display",
                                                                    type="number",
                                                                    value=profile["target_protein_g"],
                                                                    disabled=True,
                                                                ),
                                                                dcc.Input(
                                                                    id="target-carbs-display",
                                                                    type="number",
                                                                    value=profile["target_carbs_g"],
                                                                    disabled=True,
                                                                ),
                                                                dcc.Input(
                                                                    id="target-fat-display",
                                                                    type="number",
                                                                    value=profile["target_fat_g"],
                                                                    disabled=True,
                                                                ),
                                                                html.Button("Save Targets", id="save-profile", n_clicks=0, className="primary-btn"),
                                                            ],
                                                            className="settings-grid",
                                                        ),
                                                        html.Div(id="profile-message", className="callout"),
                                                    ],
                                                    className="panel",
                                                ),
                                            ],
                                            className="settings-shell",
                                        ),
                                    ],
                                    id="tab-settings",
                                    className="tab-panel",
                                    style={"display": "none"},
                                ),
                            ],
                            className="main-scroll",
                        )
                    ],
                    className="content-shell",
                ),
            ],
            className="main-area",
        ),
    ],
    id="app-root",
    className=f"app-shell theme-{default_theme}",
)


@app.callback(
    Output("profile-message", "children"),
    Output("refresh-token", "data", allow_duplicate=True),
    Input("save-profile", "n_clicks"),
    State("age", "value"),
    State("sex", "value"),
    State("height_in", "value"),
    State("weight_lbs", "value"),
    State("activity_level", "value"),
    State("goal", "value"),
    prevent_initial_call=True,
)
def save_profile(n_clicks: int, age: int, sex: str, height_in: float, weight_lbs: float, activity_level: str, goal: str):
    if not n_clicks:
        return no_update, no_update

    targets = calculate_targets(age, sex, height_in, weight_lbs, activity_level, goal)
    execute(
        """
        UPDATE user_profile
        SET age = ?, sex = ?, height_in = ?, weight_lbs = ?, activity_level = ?, goal = ?,
            target_calories = ?, target_protein_g = ?, target_carbs_g = ?, target_fat_g = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = 1
        """,
        (
            age,
            sex,
            height_in,
            weight_lbs,
            activity_level,
            goal,
            targets["calories"],
            targets["protein_g"],
            targets["carbs_g"],
            targets["fat_g"],
        ),
    )
    message = (
        f"Saved targets for a {goal} phase: {targets['calories']} cals, "
        f"{targets['protein_g']}g protein, {targets['carbs_g']}g carbs, {targets['fat_g']}g fat."
    )
    return message, n_clicks


@app.callback(
    Output("food-message", "children"),
    Output("refresh-token", "data", allow_duplicate=True),
    Input("log-food", "n_clicks"),
    State("food-id", "value"),
    State("servings", "value"),
    State("meal", "value"),
    State("log-date", "date"),
    prevent_initial_call=True,
)
def log_food(n_clicks: int, food_id: int, servings: float, meal: str, log_date: str):
    if not n_clicks:
        return no_update, no_update
    if not food_id:
        return "Pick a food before logging.", no_update

    food = get_df("SELECT * FROM foods WHERE id = ?", (food_id,))
    if food.empty:
        return "That food could not be found.", no_update

    row = food.iloc[0]
    execute(
        """
        INSERT INTO nutrition_logs (
            log_date, meal, food_id, food_name, servings, calories, protein_g, carbs_g, fat_g, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            log_date,
            meal,
            int(row["id"]),
            row["description"],
            servings,
            float(row["calories"]) * servings,
            float(row["protein_g"]) * servings,
            float(row["carbs_g"]) * servings,
            float(row["fat_g"]) * servings,
            "Logged from dashboard",
        ),
    )
    return f"Logged {servings} serving(s) of {row['description']} for {meal}.", n_clicks


@app.callback(
    Output("upload-message", "children"),
    Output("refresh-token", "data", allow_duplicate=True),
    Input("upload-nutrition", "contents"),
    State("upload-nutrition", "filename"),
    prevent_initial_call=True,
)
def upload_nutrition(contents: str, filename: str):
    if not contents:
        return no_update, no_update

    try:
        _, content_string = contents.split(",", 1)
        decoded = base64.b64decode(content_string)
        df = pd.read_csv(io.StringIO(decoded.decode("utf-8")))
        df.columns = [col.strip().lower() for col in df.columns]
        expected = ["date", "meal", "food_name", "servings", "calories", "protein_g", "carbs_g", "fat_g"]
        missing = [col for col in expected if col not in df.columns]
        if missing:
            return f"Upload failed. Missing columns: {', '.join(missing)}", no_update

        df["date"] = pd.to_datetime(df["date"]).dt.date.astype(str)
        for col in ["servings", "calories", "protein_g", "carbs_g", "fat_g"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        upload_rows = [
            (
                row["date"],
                row["meal"],
                None,
                row["food_name"],
                row["servings"],
                row["calories"],
                row["protein_g"],
                row["carbs_g"],
                row["fat_g"],
                f"Uploaded from {filename}",
            )
            for _, row in df.iterrows()
        ]

        with db_connect() as conn:
            conn.executemany(
                """
                INSERT INTO nutrition_logs (
                    log_date, meal, food_id, food_name, servings, calories, protein_g, carbs_g, fat_g, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                upload_rows,
            )
            conn.commit()

        return f"Imported {len(upload_rows)} nutrition rows from {filename}.", len(upload_rows)
    except Exception as exc:
        return f"Upload failed: {exc}", no_update


@app.callback(
    Output("profile-stats", "children"),
    Output("volume-chart", "figure"),
    Output("macro-chart", "figure"),
    Output("target-chart", "figure"),
    Output("logs-table", "data"),
    Output("dashboard-snapshot", "children"),
    Output("dashboard-highlights", "children"),
    Output("recent-activity", "children"),
    Output("target-calories-display", "value"),
    Output("target-protein-display", "value"),
    Output("target-carbs-display", "value"),
    Output("target-fat-display", "value"),
    Input("refresh-token", "data"),
    Input("theme-mode", "data"),
)
def refresh_dashboard(_token: int, theme: str):
    profile = fetch_profile()
    return (
        nutrition_progress_cards(),
        volume_chart(theme),
        macro_chart(theme),
        target_vs_actual_chart(theme),
        recent_logs().to_dict("records"),
        snapshot_content(),
        dashboard_highlights(),
        recent_activity_items(),
        profile["target_calories"],
        profile["target_protein_g"],
        profile["target_carbs_g"],
        profile["target_fat_g"],
    )


@app.callback(
    Output("exercise-chart", "figure"),
    Input("exercise-filter", "value"),
    Input("refresh-token", "data"),
    Input("theme-mode", "data"),
)
def refresh_exercise_chart(selected_exercise: str, _token: int, theme: str):
    return exercise_chart(selected_exercise, theme)


@app.callback(
    Output("theme-mode", "data"),
    Output("theme-toggle", "children"),
    Output("theme-toggle", "className"),
    Output("app-root", "className"),
    Input("theme-toggle", "n_clicks"),
    State("theme-mode", "data"),
    prevent_initial_call=False,
)
def toggle_theme(n_clicks: int, theme: str):
    if n_clicks:
        theme = "light" if theme == "dark" else "dark"
    else:
        theme = theme or default_theme
    button_label = "Switch to light mode" if theme == "dark" else "Switch to dark mode"
    button_class = "secondary-btn secondary-btn-dark" if theme == "dark" else "secondary-btn"
    return theme, button_label, button_class, f"app-shell theme-{theme}"


@app.callback(
    Output("active-tab", "data"),
    Output("nav-dashboard", "className"),
    Output("nav-nutrition", "className"),
    Output("nav-workouts", "className"),
    Output("nav-analytics", "className"),
    Output("nav-settings", "className"),
    Output("tab-dashboard", "style"),
    Output("tab-nutrition", "style"),
    Output("tab-workouts", "style"),
    Output("tab-analytics", "style"),
    Output("tab-settings", "style"),
    Input("nav-dashboard", "n_clicks"),
    Input("nav-nutrition", "n_clicks"),
    Input("nav-workouts", "n_clicks"),
    Input("nav-analytics", "n_clicks"),
    Input("nav-settings", "n_clicks"),
    State("active-tab", "data"),
)
def switch_tab(
    dashboard_clicks: int,
    nutrition_clicks: int,
    workouts_clicks: int,
    analytics_clicks: int,
    settings_clicks: int,
    current_tab: str,
):
    del dashboard_clicks, nutrition_clicks, workouts_clicks, analytics_clicks, settings_clicks
    triggered = dash.callback_context.triggered[0]["prop_id"].split(".")[0] if dash.callback_context.triggered else ""
    active_tab = {
        "nav-dashboard": "dashboard",
        "nav-nutrition": "nutrition",
        "nav-workouts": "workouts",
        "nav-analytics": "analytics",
        "nav-settings": "settings",
    }.get(triggered, current_tab or "dashboard")

    tabs = ["dashboard", "nutrition", "workouts", "analytics", "settings"]
    nav_classes = ["nav-btn nav-btn-active" if tab == active_tab else "nav-btn" for tab in tabs]
    panel_styles = [{"display": "block"} if tab == active_tab else {"display": "none"} for tab in tabs]

    return (active_tab, *nav_classes, *panel_styles)


if __name__ == "__main__":
    app.run(debug=True)
