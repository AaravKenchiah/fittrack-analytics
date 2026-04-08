import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "fittrack.db"


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workout_name TEXT NOT NULL,
                workout_start TEXT NOT NULL,
                workout_end TEXT,
                workout_date TEXT NOT NULL,
                exercise TEXT NOT NULL,
                set_number INTEGER NOT NULL,
                reps INTEGER NOT NULL,
                weight_lbs REAL NOT NULL,
                volume_lbs REAL NOT NULL,
                is_warmup INTEGER NOT NULL DEFAULT 0,
                is_max INTEGER NOT NULL DEFAULT 0,
                failed INTEGER NOT NULL DEFAULT 0,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS foods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL DEFAULT 'seed',
                source_food_id TEXT,
                description TEXT NOT NULL,
                brand_owner TEXT,
                serving_size REAL NOT NULL,
                serving_unit TEXT NOT NULL,
                calories REAL NOT NULL,
                protein_g REAL NOT NULL,
                carbs_g REAL NOT NULL,
                fat_g REAL NOT NULL,
                fiber_g REAL NOT NULL DEFAULT 0,
                UNIQUE(source, source_food_id)
            );

            CREATE TABLE IF NOT EXISTS nutrition_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_date TEXT NOT NULL,
                meal TEXT NOT NULL,
                food_id INTEGER,
                food_name TEXT NOT NULL,
                servings REAL NOT NULL,
                calories REAL NOT NULL,
                protein_g REAL NOT NULL,
                carbs_g REAL NOT NULL,
                fat_g REAL NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (food_id) REFERENCES foods(id)
            );

            CREATE TABLE IF NOT EXISTS user_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                age INTEGER NOT NULL DEFAULT 25,
                sex TEXT NOT NULL DEFAULT 'male',
                height_in REAL NOT NULL DEFAULT 70,
                weight_lbs REAL NOT NULL DEFAULT 180,
                activity_level TEXT NOT NULL DEFAULT 'moderate',
                goal TEXT NOT NULL DEFAULT 'bulk',
                target_calories REAL NOT NULL DEFAULT 2800,
                target_protein_g REAL NOT NULL DEFAULT 180,
                target_carbs_g REAL NOT NULL DEFAULT 330,
                target_fat_g REAL NOT NULL DEFAULT 78,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            INSERT INTO user_profile (
                id,
                age,
                sex,
                height_in,
                weight_lbs,
                activity_level,
                goal,
                target_calories,
                target_protein_g,
                target_carbs_g,
                target_fat_g
            )
            SELECT 1, 25, 'male', 70, 180, 'moderate', 'bulk', 2800, 180, 330, 78
            WHERE NOT EXISTS (SELECT 1 FROM user_profile WHERE id = 1);

            CREATE INDEX IF NOT EXISTS idx_workouts_date ON workouts(workout_date);
            CREATE INDEX IF NOT EXISTS idx_workouts_exercise ON workouts(exercise);
            CREATE INDEX IF NOT EXISTS idx_nutrition_logs_date ON nutrition_logs(log_date);
            CREATE INDEX IF NOT EXISTS idx_foods_description ON foods(description);
            """
        )

    print(f"Database ready at {DB_PATH}")


if __name__ == "__main__":
    main()
