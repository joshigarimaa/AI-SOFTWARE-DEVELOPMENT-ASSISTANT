
from contextlib import asynccontextmanager

from app.database.connection import DATABASE_URL
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.engine import make_url


@asynccontextmanager
async def postgres_checkpointer():
    """
    Create and manage a PostgreSQL-backed LangGraph checkpointer.

    Uses the existing database URL with the Psycopg 3 driver.
    The original SQLAlchemy connection configuration remains unchanged.
    """

    database_url = make_url(DATABASE_URL)

    psycopg_url = database_url.set(
        drivername="postgresql"
    ).render_as_string(hide_password=False)

    pool = AsyncConnectionPool(
        conninfo=psycopg_url,
        min_size=1,
        max_size=5,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
        },
        open=False,
    )

    try:
        await pool.open(wait=True)

        checkpointer = AsyncPostgresSaver(pool)

        # Create LangGraph checkpoint tables if they do not exist.
        await checkpointer.setup()

        yield checkpointer

    finally:
        await pool.close()
