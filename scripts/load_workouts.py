import sqlite3
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "raw" / "strengthlog_export.csv"
DB_PATH = ROOT / "db" / "fittrack.db"


def load_strengthlog(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df.columns = [column.strip() for column in df.columns]

    required_columns = {"workout", "start", "end", "exercise", "weight", "reps"}
    missing = required_columns.difference(df.columns)
    if missing:
        raise ValueError(f"Missing expected StrengthLog columns: {sorted(missing)}")

    df["workout_start"] = pd.to_datetime(df["start"], unit="ms", errors="coerce")
    df["workout_end"] = pd.to_datetime(df["end"], unit="ms", errors="coerce")
    df["workout_date"] = df["workout_start"].dt.date.astype(str)
    df["weight_lbs"] = pd.to_numeric(df["weight"], errors="coerce").fillna(0.0)
    df["reps"] = pd.to_numeric(df["reps"], errors="coerce").fillna(0).astype(int)
    df["is_warmup"] = df["warmup"].astype(str).str.lower().eq("true").astype(int)
    df["is_max"] = df["max"].astype(str).str.lower().eq("true").astype(int)
    df["failed"] = df["fail"].astype(str).str.lower().eq("true").astype(int)
    df["notes"] = (
        df["setComment"].fillna("").astype(str).str.strip().where(
            lambda series: series.ne(""),
            df["workoutComment"].fillna("").astype(str).str.strip(),
        )
    )
    df["set_number"] = df.groupby(["workout", "start", "exercise"]).cumcount() + 1
    df["volume_lbs"] = df["weight_lbs"] * df["reps"]

    cleaned = df[
        [
            "workout",
            "workout_start",
            "workout_end",
            "workout_date",
            "exercise",
            "set_number",
            "reps",
            "weight_lbs",
            "volume_lbs",
            "is_warmup",
            "is_max",
            "failed",
            "notes",
        ]
    ].rename(columns={"workout": "workout_name"})

    cleaned = cleaned.dropna(subset=["workout_start", "exercise"])
    return cleaned


def main() -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"StrengthLog export not found at {CSV_PATH}")

    workouts = load_strengthlog(CSV_PATH)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM workouts")
        workouts.to_sql("workouts", conn, if_exists="append", index=False)

    print(f"Loaded {len(workouts)} workout rows from {CSV_PATH.name}")
    print(workouts.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
