
# Import all models to register their tables
import app.database.models  # noqa: F401
from app.database.base import Base
from app.database.connection import engine


def init_db():
    Base.metadata.create_all(bind=engine)
    print("All database tables created successfully!")


if __name__ == "__main__":
    init_db()
