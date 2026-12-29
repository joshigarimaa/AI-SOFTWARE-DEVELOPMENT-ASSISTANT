
from app.database.models.message import Message
from app.schemas.message import MessageCreate, MessageUpdate
from sqlalchemy.orm import Session


# Create a message
def create_message(
    db: Session,
    message: MessageCreate
):
    db_message = Message(
        **message.model_dump()
    )

    db.add(db_message)
    db.commit()
    db.refresh(db_message)

    return db_message


# Get a message by ID
def get_message(
    db: Session,
    message_id: int
):
    return db.query(Message).filter(
        Message.id == message_id
    ).first()


# Get all messages
def get_all_messages(db: Session):
    return db.query(Message).all()


# Get messages by conversation ID in chronological order
def get_messages_by_conversation(
    db: Session,
    conversation_id: int
):
    return (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
        .all()
    )


# Update a message
def update_message(
    db: Session,
    message_id: int,
    message_data: MessageUpdate
):
    db_message = get_message(
        db,
        message_id
    )

    if not db_message:
        return None

    update_data = message_data.model_dump(
        exclude_unset=True
    )

    for key, value in update_data.items():
        setattr(db_message, key, value)

    db.commit()
    db.refresh(db_message)

    return db_message


# Delete a message
def delete_message(
    db: Session,
    message_id: int
):
    db_message = get_message(
        db,
        message_id
    )

    if not db_message:
        return None

    db.delete(db_message)
    db.commit()

    return db_message
