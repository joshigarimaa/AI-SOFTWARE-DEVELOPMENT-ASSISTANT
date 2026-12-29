
from app.schemas.conversation import ConversationCreate
from app.schemas.message import MessageCreate
from app.services import conversation_service, message_service
from sqlalchemy.orm import Session


def create_new_conversation(
    db: Session,
    title: str | None = None,
    user_id: str | None = None,
):
    """Create a new conversation."""
    conversation_data = ConversationCreate(
        title=title,
        user_id=user_id,
        is_active=True,
    )

    return conversation_service.create_conversation(
        db,
        conversation_data,
    )


def get_active_conversation(
    db: Session,
    conversation_id: int,
):
    """Retrieve and validate an existing active conversation."""
    conversation = conversation_service.get_conversation(
        db,
        conversation_id,
    )

    if conversation is None:
        raise ValueError(
            f"Conversation with ID {conversation_id} not found."
        )

    if not conversation.is_active:
        raise ValueError(
            f"Conversation with ID {conversation_id} is inactive."
        )

    return conversation


def get_conversation_history(
    db: Session,
    conversation_id: int,
    limit: int = 10,
):
    """Retrieve the most recent messages in chronological order."""
    if limit < 1:
        raise ValueError("History limit must be greater than zero.")

    messages = message_service.get_messages_by_conversation(
        db,
        conversation_id,
    )

    return [
        {
            "role": message.role,
            "content": message.content,
        }
        for message in messages[-limit:]
    ]


def save_conversation_message(
    db: Session,
    conversation_id: int,
    role: str,
    content: str,
):
    """Save a user or assistant message."""
    message_data = MessageCreate(
        conversation_id=conversation_id,
        role=role,
        content=content,
    )

    return message_service.create_message(
        db,
        message_data,
    )
