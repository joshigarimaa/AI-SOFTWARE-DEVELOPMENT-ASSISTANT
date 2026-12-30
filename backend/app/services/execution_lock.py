
from contextlib import contextmanager

from app.database.connection import engine
from sqlalchemy import text
from sqlalchemy.engine import Engine

LOCK_NAMESPACE = 20261230


class ExecutionLockUnavailable(Exception):
    """Raised when another request is handling this execution."""


@contextmanager
def execution_resume_lock(
    execution_id: int,
    db_engine: Engine | None = None,
):
    """
    Acquire a PostgreSQL transaction-level advisory lock.

    The lock remains active until the transaction ends and works
    across application processes and workers.
    """

    if (
        not isinstance(execution_id, int)
        or isinstance(execution_id, bool)
        or execution_id < 1
        or execution_id > 2147483647
    ):
        raise ValueError("Invalid execution ID for advisory lock.")

    selected_engine = db_engine or engine

    with selected_engine.connect() as connection:
        transaction = connection.begin()

        try:
            acquired = bool(
                connection.execute(
                    text(
                        """
                        SELECT pg_try_advisory_xact_lock(
                            :namespace,
                            :execution_id
                        )
                        """
                    ),
                    {
                        "namespace": LOCK_NAMESPACE,
                        "execution_id": execution_id,
                    },
                ).scalar_one()
            )

            if not acquired:
                raise ExecutionLockUnavailable(
                    "This agent execution is already being resumed."
                )

            yield

        finally:
            if transaction.is_active:
                transaction.rollback()
