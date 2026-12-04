
import asyncio

from sqlalchemy import inspect
from app.database import engine, Base
import app.models  # Register all models


async def main():
    async with engine.connect() as connection:
        tables = await connection.run_sync(
            lambda sync_connection: inspect(sync_connection).get_table_names()
        )

        print("Database tables:")
        print(sorted(tables))

        print("\nSQLAlchemy model tables:")
        print(sorted(Base.metadata.tables.keys()))

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

