import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.database import engine
from app.models.user import User


async def main():
    try:
        email = input("Enter the existing user's email: ").strip().lower()

        if not email:
            print("Email is required.")
            return

        session_factory = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )

        async with session_factory() as db:
            result = await db.execute(
                select(User).where(User.email == email)
            )
            user = result.scalar_one_or_none()

            if user is None:
                print("No user found with that email.")
                return

            if not user.is_active:
                print("This user account is inactive.")
                return

            user.role = "admin"
            await db.commit()

            print(f"Admin access granted to {user.email}.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())