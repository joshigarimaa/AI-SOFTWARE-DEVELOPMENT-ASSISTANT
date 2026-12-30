
import argparse
import sys

from app.database.models.user import User
from app.database.session import SessionLocal
from sqlalchemy.orm import Session


def bootstrap_admin(username: str) -> None:
    db: Session = SessionLocal()

    try:
        user = (
            db.query(User)
            .filter(User.username == username)
            .first()
        )

        if user is None:
            print(f"Error: User '{username}' was not found.")
            sys.exit(1)

        if user.is_superuser:
            print(f"User '{username}' is already an administrator.")
            return

        confirmation = input(
            f"Promote '{username}' to administrator? Type YES to confirm: "
        )

        if confirmation != "YES":
            print("Operation cancelled.")
            return

        user.is_superuser = True
        db.commit()

        print(f"User '{username}' is now an administrator.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Promote an existing user to administrator."
    )
    parser.add_argument(
        "--username",
        required=True,
        help="Username of the existing account.",
    )

    args = parser.parse_args()
    bootstrap_admin(args.username)
