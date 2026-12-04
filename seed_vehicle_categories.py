
import sqlite3
from datetime import datetime, timezone

DATABASE_PATH = "taxi_app.db"

VEHICLE_CATEGORIES = [
    {
        "name": "Bike",
        "description": "Two-wheeler rides for individual passengers",
        "base_fare": 20.0,
        "per_km_rate": 8.0,
        "per_minute_rate": 1.0,
    },
    {
        "name": "Auto",
        "description": "Three-wheeler rides for short city trips",
        "base_fare": 30.0,
        "per_km_rate": 12.0,
        "per_minute_rate": 1.5,
    },
    {
        "name": "Mini",
        "description": "Affordable compact car rides",
        "base_fare": 50.0,
        "per_km_rate": 12.0,
        "per_minute_rate": 2.0,
    },
    {
        "name": "Sedan",
        "description": "Comfortable sedan rides",
        "base_fare": 70.0,
        "per_km_rate": 15.0,
        "per_minute_rate": 2.5,
    },
    {
        "name": "SUV",
        "description": "Spacious rides for groups and extra luggage",
        "base_fare": 100.0,
        "per_km_rate": 20.0,
        "per_minute_rate": 3.0,
    },
]


def seed_vehicle_categories():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

        for category in VEHICLE_CATEGORIES:
            cursor.execute(
                """
                INSERT INTO vehicle_categories (
                    name,
                    description,
                    base_fare,
                    per_km_rate,
                    per_minute_rate,
                    is_active,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO NOTHING
                """,
                (
                    category["name"],
                    category["description"],
                    category["base_fare"],
                    category["per_km_rate"],
                    category["per_minute_rate"],
                    True,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

        connection.commit()

        # Fetch all categories after inserting
        cursor.execute(
            """
            SELECT id, name, is_active, base_fare, per_km_rate
            FROM vehicle_categories
            ORDER BY id
            """
        )

        print("\nVehicle categories in database:")
        print("-" * 65)

        for row in cursor.fetchall():
            print(
                f"ID: {row[0]} | Name: {row[1]} | "
                f"Active: {row[2]} | Base fare: {row[3]} | "
                f"Per km: {row[4]}"
            )

        print("\nVehicle category seeding completed successfully.")

    finally:
        connection.close()


if __name__ == "__main__":
    seed_vehicle_categories()
