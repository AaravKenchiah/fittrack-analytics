import argparse
import os
import sqlite3
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "fittrack.db"
SEARCH_URL = "https://api.nal.usda.gov/fdc/v1/foods/search"

NUTRIENT_MAP = {
    "Protein": "protein_g",
    "Carbohydrate, by difference": "carbs_g",
    "Total lipid (fat)": "fat_g",
    "Energy": "calories",
    "Fiber, total dietary": "fiber_g",
}


def extract_macros(food: dict) -> dict:
    macros = {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0}
    for nutrient in food.get("foodNutrients", []):
        name = nutrient.get("nutrientName")
        target = NUTRIENT_MAP.get(name)
        if target:
            macros[target] = float(nutrient.get("value") or 0.0)
    return macros


def import_foods(query: str, limit: int) -> int:
    api_key = os.environ.get("FDC_API_KEY")
    if not api_key:
        raise RuntimeError("Set FDC_API_KEY before running this script.")

    response = requests.post(
        SEARCH_URL,
        params={"api_key": api_key},
        json={"query": query, "pageSize": limit},
        timeout=30,
    )
    response.raise_for_status()
    foods = response.json().get("foods", [])

    rows = []
    for food in foods:
        macros = extract_macros(food)
        rows.append(
            (
                "usda_fdc",
                str(food.get("fdcId")),
                food.get("description", "Unknown food"),
                food.get("brandOwner"),
                float(food.get("servingSize") or 100.0),
                food.get("servingSizeUnit") or "g",
                macros["calories"],
                macros["protein_g"],
                macros["carbs_g"],
                macros["fat_g"],
                macros["fiber_g"],
            )
        )

    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO foods (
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
            rows,
        )
        conn.commit()

    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Import foods from USDA FoodData Central into SQLite.")
    parser.add_argument("query", help="Search query, for example 'fairlife protein shake'")
    parser.add_argument("--limit", type=int, default=25, help="Maximum number of foods to import")
    args = parser.parse_args()

    count = import_foods(args.query, args.limit)
    print(f"Imported {count} USDA foods for query: {args.query}")


if __name__ == "__main__":
    main()
