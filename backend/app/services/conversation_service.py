from sqlalchemy.orm import Session

from app.database.models.conversation import Conversation
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate
)


# Create a conversation
def create_conversation(
    db: Session,
    conversation: ConversationCreate
):

    db_conversation = Conversation(
        **conversation.model_dump()
    )

    db.add(db_conversation)
    db.commit()
    db.refresh(db_conversation)

    return db_conversation


# Get a conversation by ID
def get_conversation(
    db: Session,
    conversation_id: int
):

    return db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()


# Get all conversations
def get_all_conversations(db: Session):

    return db.query(Conversation).all()


# Get conversations by user ID
def get_conversations_by_user(
    db: Session,
    user_id: str
):

    return db.query(Conversation).filter(
        Conversation.user_id == user_id
    ).all()


# Update a conversation
def update_conversation(
    db: Session,
    conversation_id: int,
    conversation_data: ConversationUpdate
):

    db_conversation = get_conversation(
        db,
        conversation_id
    )

    if not db_conversation:
        return None

    update_data = conversation_data.model_dump(
        exclude_unset=True
    )

    for key, value in update_data.items():
        setattr(db_conversation, key, value)

    db.commit()
    db.refresh(db_conversation)

    return db_conversation


# Delete a conversation
def delete_conversation(
    db: Session,
    conversation_id: int
):

    db_conversation = get_conversation(
        db,
        conversation_id
    )

    if not db_conversation:
        return None

    db.delete(db_conversation)
    db.commit()

    return db_conversation