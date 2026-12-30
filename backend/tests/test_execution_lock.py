
import pytest
from app.database.test_session import test_engine
from app.services.execution_lock import (
    ExecutionLockUnavailable,
    execution_resume_lock,
)


def test_execution_lock_can_be_acquired():
    with execution_resume_lock(
        900001,
        db_engine=test_engine,
    ):
        assert True


def test_same_execution_cannot_be_locked_twice():
    with (
        execution_resume_lock(
            900002,
            db_engine=test_engine,
        ),
        pytest.raises(ExecutionLockUnavailable),
        execution_resume_lock(
            900002,
            db_engine=test_engine,
        ),
    ):
        pytest.fail("Duplicate execution lock was acquired.")


def test_different_executions_can_be_locked_independently():
    with (
        execution_resume_lock(
            900003,
            db_engine=test_engine,
        ),
        execution_resume_lock(
            900004,
            db_engine=test_engine,
        ),
    ):
        assert True


def test_lock_is_released_after_context_exit():
    execution_id = 900005

    with execution_resume_lock(
        execution_id,
        db_engine=test_engine,
    ):
        pass

    # The same execution can be locked again after release.
    with execution_resume_lock(
        execution_id,
        db_engine=test_engine,
    ):
        assert True


def test_lock_is_released_after_exception():
    execution_id = 900006

    with (
        pytest.raises(RuntimeError, match="simulated failure"),
        execution_resume_lock(
            execution_id,
            db_engine=test_engine,
        ),
    ):
        raise RuntimeError("simulated failure")

    # The lock must still be available after an exception.
    with execution_resume_lock(
        execution_id,
        db_engine=test_engine,
    ):
        assert True
