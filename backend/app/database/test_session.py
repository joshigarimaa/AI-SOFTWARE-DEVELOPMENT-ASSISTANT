
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


# Load only the isolated test database configuration
load_dotenv(".env.test", override=True)

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:
    raise ValueError(
        "TEST_DATABASE_URL is not configured in .env.test"
    )

if not TEST_DATABASE_URL.startswith("postgresql+psycopg2://"):
    raise ValueError(
        "Test database must use the psycopg2 driver"
    )


# Create a separate test database engine
test_engine = create_engine(
    TEST_DATABASE_URL,
    pool_pre_ping=True
)


# Create test database sessions
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine
)
