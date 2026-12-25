
from app.database.connection import engine
from app.database.base import Base

# Import all models to register their tables
from app.database import models


def init_db():
    Base.metadata.create_all(bind=engine)
    print("All database tables created successfully!")


if __name__ == "__main__":
    init_db()
