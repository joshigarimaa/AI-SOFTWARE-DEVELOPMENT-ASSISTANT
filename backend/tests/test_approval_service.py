
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from app.schemas.approval import ApprovalDecision, ApprovalRequestCreate
from app.services import approval_service


def create_request_data(**overrides):
    data = {
        "execution_id": None,
        "requested_by": "testing_agent",
        "action_type": "run_tests",
        "title": "Run project tests",
        "description": "Request permission to execute pytest.",
        "action_payload": {"command": "pytest -v"},
        "expires_at": None,
    }
    data.update(overrides)
    return ApprovalRequestCreate(**data)


def create_decision_data(decision="approved"):
    return ApprovalDecision(
        decision=decision,
        decided_by="admin",
        decision_comment="Reviewed and decided.",
    )


def test_create_approval_request():
    db = MagicMock()
    expected_approval = MagicMock(status="pending")

    with patch.object(
        approval_service,
        "ApprovalRequest",
        return_value=expected_approval,
    ):
        result = approval_service.create_approval_request(
            db,
            create_request_data(),
        )

    assert result.status == "pending"
    db.add.assert_called_once_with(expected_approval)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(expected_approval)


def test_create_approval_with_invalid_execution():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(ValueError, match="Agent execution not found"):
        approval_service.create_approval_request(
            db,
            create_request_data(execution_id=999),
        )

    db.add.assert_not_called()


def test_create_approval_with_expired_timestamp():
    db = MagicMock()
    past_time = datetime.now(UTC) - timedelta(minutes=5)

    with pytest.raises(ValueError, match="must be in the future"):
        approval_service.create_approval_request(
            db,
            create_request_data(expires_at=past_time),
        )

    db.add.assert_not_called()


def test_create_approval_without_timezone():
    db = MagicMock()
    naive_time = datetime.now() + timedelta(hours=1)

    with pytest.raises(ValueError, match="must include a timezone"):
        approval_service.create_approval_request(
            db,
            create_request_data(expires_at=naive_time),
        )

    db.add.assert_not_called()


def test_get_approval_request():
    db = MagicMock()
    expected_approval = MagicMock(id=1)

    db.query.return_value.filter.return_value.first.return_value = (
        expected_approval
    )

    result = approval_service.get_approval_request(db, 1)

    assert result == expected_approval



def test_get_approval_for_execution():
    db = MagicMock()
    expected_approval = MagicMock(
        id=10,
        execution_id=5,
        action_type="run_tests",
    )

    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
        expected_approval
    )

    result = approval_service.get_approval_for_execution(
        db,
        execution_id=5,
        action_type="run_tests",
    )

    assert result == expected_approval


def test_get_approval_for_execution_not_found():
    db = MagicMock()

    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
        None
    )

    result = approval_service.get_approval_for_execution(
        db,
        execution_id=999,
        action_type="run_tests",
    )

    assert result is None



def test_get_all_approval_requests():
    db = MagicMock()
    expected_approvals = [MagicMock(id=1), MagicMock(id=2)]

    db.query.return_value.order_by.return_value.all.return_value = (
        expected_approvals
    )

    result = approval_service.get_all_approval_requests(db)

    assert result == expected_approvals


def test_approve_pending_request():
    db = MagicMock()
    db.execute.return_value.rowcount = 1

    expected_approval = MagicMock(
        id=1,
        status="pending",
        expires_at=None,
    )

    with patch.object(
        approval_service,
        "get_approval_request",
        return_value=expected_approval,
    ):
        result = approval_service.decide_approval_request(
            db,
            1,
            create_decision_data("approved"),
        )

    assert result == expected_approval
    db.execute.assert_called_once()
    db.commit.assert_called_once()


def test_reject_pending_request():
    db = MagicMock()
    db.execute.return_value.rowcount = 1

    expected_approval = MagicMock(
        id=1,
        status="pending",
        expires_at=None,
    )

    with patch.object(
        approval_service,
        "get_approval_request",
        return_value=expected_approval,
    ):
        result = approval_service.decide_approval_request(
            db,
            1,
            create_decision_data("rejected"),
        )

    assert result == expected_approval
    db.execute.assert_called_once()
    db.commit.assert_called_once()


def test_decide_nonexistent_request():
    db = MagicMock()

    with patch.object(
        approval_service,
        "get_approval_request",
        return_value=None,
    ), pytest.raises(ValueError, match="not found"):
        approval_service.decide_approval_request(
            db,
            999,
            create_decision_data(),
        )

    db.execute.assert_not_called()


@pytest.mark.parametrize("status", ["approved", "rejected", "expired"])
def test_decide_already_processed_request(status):
    db = MagicMock()
    existing_approval = MagicMock(status=status)

    with patch.object(
        approval_service,
        "get_approval_request",
        return_value=existing_approval,
    ), pytest.raises(ValueError, match="already"):
        approval_service.decide_approval_request(
            db,
            1,
            create_decision_data(),
        )

    db.execute.assert_not_called()


def test_decide_expired_request():
    db = MagicMock()
    expired_time = datetime.now(UTC) - timedelta(minutes=5)

    existing_approval = MagicMock(
        status="pending",
        expires_at=expired_time,
    )

    with patch.object(
        approval_service,
        "get_approval_request",
        return_value=existing_approval,
    ), pytest.raises(ValueError, match="has expired"):
        approval_service.decide_approval_request(
            db,
            1,
            create_decision_data(),
        )

    db.execute.assert_called_once()
    db.commit.assert_called_once()


def test_concurrent_decision_not_updated():
    db = MagicMock()
    db.execute.return_value.rowcount = 0

    expected_approval = MagicMock(
        id=1,
        status="pending",
        expires_at=None,
    )

    with patch.object(
        approval_service,
        "get_approval_request",
        return_value=expected_approval,
    ), pytest.raises(
        ValueError,
        match="no longer pending or has expired",
    ):
        approval_service.decide_approval_request(
            db,
            1,
            create_decision_data(),
        )

    db.rollback.assert_called_once()


from sqlalchemy.exc import IntegrityError


def test_create_duplicate_approval_returns_existing():
    db = MagicMock()

    execution = MagicMock(id=5)
    existing_approval = MagicMock(
        id=10,
        execution_id=5,
        action_type="run_tests",
        action_payload={"command": "pytest -v"},
    )

    with (
        patch.object(
            approval_service,
            "AgentExecution",
        ),
        patch.object(
            approval_service,
            "get_approval_for_execution",
            return_value=existing_approval,
        ),
    ):
        db.query.return_value.filter.return_value.first.return_value = (
            execution
        )

        result = approval_service.create_approval_request(
            db,
            create_request_data(execution_id=5),
        )

    assert result == existing_approval
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_duplicate_approval_with_different_payload():
    db = MagicMock()

    execution = MagicMock(id=5)
    existing_approval = MagicMock(
        id=10,
        execution_id=5,
        action_type="run_tests",
        action_payload={"command": "pytest -v"},
    )

    with (
        patch.object(
            approval_service,
            "get_approval_for_execution",
            return_value=existing_approval,
        ),
        pytest.raises(
            ValueError,
            match="different payload",
        ),
    ):
        db.query.return_value.filter.return_value.first.return_value = (
            execution
        )

        approval_service.create_approval_request(
            db,
            create_request_data(
                execution_id=5,
                action_payload={"command": "pytest -q"},
            ),
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_concurrent_duplicate_returns_existing():
    db = MagicMock()

    execution = MagicMock(id=5)
    existing_approval = MagicMock(
        id=10,
        execution_id=5,
        action_type="run_tests",
        action_payload={"command": "pytest -v"},
    )

    db.query.return_value.filter.return_value.first.return_value = (
        execution
    )

    db.commit.side_effect = IntegrityError(
        "duplicate approval",
        {},
        Exception("unique constraint violation"),
    )

    with patch.object(
        approval_service,
        "get_approval_for_execution",
        side_effect=[None, existing_approval],
    ):
        result = approval_service.create_approval_request(
            db,
            create_request_data(execution_id=5),
        )

    assert result == existing_approval
    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.rollback.assert_called_once()
