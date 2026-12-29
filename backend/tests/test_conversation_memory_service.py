
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.services import conversation_memory_service


def test_create_new_conversation():
    db = MagicMock()
    expected_conversation = SimpleNamespace(id=1, title="Test conversation")

    conversation_memory_service.conversation_service.create_conversation = (
        MagicMock(return_value=expected_conversation)
    )

    result = conversation_memory_service.create_new_conversation(
        db,
        title="Test conversation",
    )

    assert result.id == 1
    assert result.title == "Test conversation"


def test_get_active_conversation():
    db = MagicMock()
    expected_conversation = SimpleNamespace(
        id=1,
        is_active=True,
    )

    conversation_memory_service.conversation_service.get_conversation = (
        MagicMock(return_value=expected_conversation)
    )

    result = conversation_memory_service.get_active_conversation(db, 1)

    assert result.id == 1
    assert result.is_active is True


def test_get_nonexistent_conversation():
    db = MagicMock()

    conversation_memory_service.conversation_service.get_conversation = (
        MagicMock(return_value=None)
    )

    with pytest.raises(ValueError, match="not found"):
        conversation_memory_service.get_active_conversation(db, 999)


def test_get_inactive_conversation():
    db = MagicMock()
    inactive_conversation = SimpleNamespace(
        id=1,
        is_active=False,
    )

    conversation_memory_service.conversation_service.get_conversation = (
        MagicMock(return_value=inactive_conversation)
    )

    with pytest.raises(ValueError, match="inactive"):
        conversation_memory_service.get_active_conversation(db, 1)


def test_get_conversation_history():
    db = MagicMock()

    messages = [
        SimpleNamespace(role="user", content="Hello"),
        SimpleNamespace(role="assistant", content="Hi"),
    ]

    conversation_memory_service.message_service.get_messages_by_conversation = (
        MagicMock(return_value=messages)
    )

    result = conversation_memory_service.get_conversation_history(db, 1)

    assert result == [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi"},
    ]


def test_get_conversation_history_limit():
    db = MagicMock()

    messages = [
        SimpleNamespace(role="user", content=f"Message {i}")
        for i in range(15)
    ]

    conversation_memory_service.message_service.get_messages_by_conversation = (
        MagicMock(return_value=messages)
    )

    result = conversation_memory_service.get_conversation_history(
        db,
        conversation_id=1,
        limit=10,
    )

    assert len(result) == 10
    assert result[0]["content"] == "Message 5"
    assert result[-1]["content"] == "Message 14"


def test_invalid_history_limit():
    db = MagicMock()

    with pytest.raises(ValueError, match="greater than zero"):
        conversation_memory_service.get_conversation_history(
            db,
            conversation_id=1,
            limit=0,
        )


@pytest.mark.parametrize("role", ["user", "assistant"])
def test_save_conversation_message(role):
    db = MagicMock()
    expected_message = SimpleNamespace(
        id=1,
        conversation_id=1,
        role=role,
        content="Test message",
    )

    conversation_memory_service.message_service.create_message = (
        MagicMock(return_value=expected_message)
    )

    result = conversation_memory_service.save_conversation_message(
        db,
        conversation_id=1,
        role=role,
        content="Test message",
    )

    assert result.role == role
    assert result.content == "Test message"
