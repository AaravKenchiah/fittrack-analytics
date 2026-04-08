import sqlite3
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "fittrack.db"

FOOD_ROWS = [
    ("usda_seed", "1001", "Chicken breast, cooked", "USDA Seed", 4, "oz", 187, 35, 0, 4, 0),
    ("usda_seed", "1002", "Ground turkey, lean", "USDA Seed", 4, "oz", 170, 22, 0, 9, 0),
    ("usda_seed", "1003", "Salmon fillet", "USDA Seed", 4, "oz", 233, 25, 0, 14, 0),
    ("usda_seed", "1004", "Nonfat Greek yogurt", "USDA Seed", 1, "cup", 130, 23, 9, 0, 0),
    ("usda_seed", "1005", "Whole egg", "USDA Seed", 1, "large", 72, 6, 0.4, 5, 0),
    ("usda_seed", "1006", "Egg whites", "USDA Seed", 3, "egg whites", 51, 11, 1, 0, 0),
    ("usda_seed", "1007", "White rice, cooked", "USDA Seed", 1, "cup", 205, 4, 45, 0.4, 0.6),
    ("usda_seed", "1008", "Brown rice, cooked", "USDA Seed", 1, "cup", 216, 5, 45, 1.8, 3.5),
    ("usda_seed", "1009", "Oatmeal, cooked", "USDA Seed", 1, "cup", 154, 6, 28, 3, 4),
    ("usda_seed", "1010", "Sweet potato", "USDA Seed", 1, "medium", 112, 2, 26, 0.1, 4),
    ("usda_seed", "1011", "Banana", "USDA Seed", 1, "medium", 105, 1.3, 27, 0.4, 3),
    ("usda_seed", "1012", "Blueberries", "USDA Seed", 1, "cup", 84, 1.1, 21, 0.5, 3.6),
    ("usda_seed", "1013", "Broccoli", "USDA Seed", 1, "cup", 55, 3.7, 11, 0.6, 5.1),
    ("usda_seed", "1014", "Avocado", "USDA Seed", 1, "medium", 240, 3, 12.8, 22, 10),
    ("usda_seed", "1015", "Peanut butter", "USDA Seed", 2, "tbsp", 190, 7, 8, 16, 2),
    ("usda_seed", "1016", "Olive oil", "USDA Seed", 1, "tbsp", 119, 0, 0, 13.5, 0),
    ("usda_seed", "1017", "Whey protein", "USDA Seed", 1, "scoop", 120, 24, 3, 1.5, 0),
    ("usda_seed", "1018", "Fairlife Core Power", "USDA Seed", 1, "bottle", 170, 26, 8, 4.5, 0),
    ("usda_seed", "1019", "Chipotle chicken bowl", "USDA Seed", 1, "bowl", 760, 55, 74, 28, 10),
    ("usda_seed", "1020", "Quest protein bar", "USDA Seed", 1, "bar", 200, 21, 22, 8, 14),
]


def seed_foods(conn: sqlite3.Connection) -> None:
    conn.executemany(
        """
        INSERT OR IGNORE INTO foods (
            source,
            source_food_id,
            description,
            brand_owner,
            serving_size,
            serving_unit,
            calories,
            protein_g,
            carbs_g,
            fat_g,
            fiber_g
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        FOOD_ROWS,
    )


def seed_logs(conn: sqlite3.Connection) -> None:
    workout_dates = pd.read_sql(
        "SELECT DISTINCT workout_date FROM workouts ORDER BY workout_date DESC LIMIT 10",
        conn,
    )
    if workout_dates.empty:
        dates = pd.date_range(end=pd.Timestamp.today().normalize(), periods=7).date
    else:
        dates = pd.to_datetime(workout_dates["workout_date"]).sort_values().dt.date.tolist()

    food_lookup = pd.read_sql(
        "SELECT id, description, calories, protein_g, carbs_g, fat_g FROM foods ORDER BY id",
        conn,
    ).set_index("description")

    sample_plan = [
        ("Breakfast", "Oatmeal, cooked", 1.0),
        ("Breakfast", "Whey protein", 1.0),
        ("Lunch", "Chicken breast, cooked", 1.5),
        ("Lunch", "White rice, cooked", 1.5),
        ("Dinner", "Salmon fillet", 1.0),
        ("Dinner", "Sweet potato", 1.0),
        ("Snack", "Fairlife Core Power", 1.0),
        ("Snack", "Quest protein bar", 1.0),
    ]

    existing_count = conn.execute("SELECT COUNT(*) FROM nutrition_logs").fetchone()[0]
    if existing_count:
        return

    rows = []
    for log_date in dates:
        for meal, food_name, servings in sample_plan:
            food = food_lookup.loc[food_name]
            rows.append(
                (
                    str(log_date),
                    meal,
                    int(food["id"]),
                    food_name,
                    servings,
                    float(food["calories"]) * servings,
                    float(food["protein_g"]) * servings,
                    float(food["carbs_g"]) * servings,
                    float(food["fat_g"]) * servings,
                    "Seeded demo data",
                )
            )

    conn.executemany(
        """
        INSERT INTO nutrition_logs (
            log_date,
            meal,
            food_id,
            food_name,
            servings,
            calories,
            protein_g,
            carbs_g,
            fat_g,
            notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def main() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        seed_foods(conn)
        seed_logs(conn)

    print("Seeded food catalog and demo nutrition logs.")


if __name__ == "__main__":
    main()
