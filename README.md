# FitTrack Analytics

FitTrack Analytics is a fitness data project built around real workout and nutrition data.
It starts as a weekend data analyst build: ingest exports from StrengthLog and MyFitnessPal,
clean them with Python, load them into SQLite, analyze trends with SQL, and present the
results in a Plotly Dash dashboard.

This repo is also the foundation for a larger FitTrack product roadmap. The analytics pipeline
comes first, and the future app layers a FastAPI backend, Supabase, and a React Native client
on top of the same core data model and insight queries.

## What this project is

- A portfolio-ready data analytics project using your own fitness data
- An end-to-end ETL + SQL + dashboard workflow
- A stepping stone toward a full fitness tracking app

## What this project is not

- Not a full mobile app yet
- Not a production backend yet
- Not an auth-heavy SaaS product

## Current scope

The current build focuses on:

- importing StrengthLog workout exports
- importing MyFitnessPal nutrition exports
- cleaning and normalizing the data with Python
- storing it in SQLite
- writing SQL queries for training and nutrition insights
- visualizing trends in a Dash dashboard

## Project docs

- [Weekend Data Analyst Build](WEEKEND_DATA_ANALYST_BUILD.md)
- [Full App Roadmap](FULL_APP_ROADMAP.md)

## Planned structure

```text
fittrack-analytics/
├── data/
│   ├── raw/
│   └── processed/
├── scripts/
│   ├── setup_db.py
│   ├── load_workouts.py
│   ├── load_nutrition.py
│   └── queries.py
├── db/
│   └── fittrack.db
├── dashboard/
│   └── app.py
├── WEEKEND_DATA_ANALYST_BUILD.md
├── FULL_APP_ROADMAP.md
└── README.md
```

## Outcome

The goal is to ship something credible and concrete:

- a clean local data pipeline
- a dashboard you can deploy and demo
- a project story that reads well on a resume and in a portfolio

## Resume version

> Built an end-to-end fitness analytics pipeline in Python and SQLite, ingesting and cleaning
> workout and nutrition exports from two sources, wrote SQL queries to surface training trends,
> and deployed an interactive Plotly Dash dashboard identifying correlations between protein
> intake and strength progression.

## License

MIT
