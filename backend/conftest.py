import os

import pytest
from app.database.test_session import TestingSessionLocal, test_engine
from dotenv import dotenv_values
from sqlalchemy import text

os.environ.setdefault("APP_ENV", "test")


@pytest.fixture(scope="session", autouse=True)
def verify_test_database():
    """
    Prevent tests from running against the production database.
    """

    test_config = dotenv_values(".env.test")
    prod_config = dotenv_values(".env")

    test_url = test_config.get("TEST_DATABASE_URL")
    prod_url = prod_config.get("DATABASE_URL")

    if not test_url or not prod_url:
        raise RuntimeError("Database configuration is missing")

    from sqlalchemy.engine import make_url

    test_parsed = make_url(test_url)
    prod_parsed = make_url(prod_url)

    if test_parsed.host == prod_parsed.host:
        raise RuntimeError(
            "Test and production databases must use different hosts"
        )

    if test_engine.url.database != "neondb":
        raise RuntimeError("Unexpected test database name")

    if test_engine.url.drivername != "postgresql+psycopg2":
        raise RuntimeError("Unexpected PostgreSQL driver")

    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar()

        assert database_name == "neondb"

    print("\nIsolated test database safety checks passed.")


@pytest.fixture(scope="function")
def test_db():
    """
    Provide an isolated transaction for each test.
    """

    connection = test_engine.connect()
    transaction = connection.begin()

    db = TestingSessionLocal(
        bind=connection,
        join_transaction_mode="create_savepoint"
    )

    try:
        yield db

    finally:
        db.close()

        if transaction.is_active:
            transaction.rollback()

        connection.close()
