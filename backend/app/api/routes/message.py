from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.message import (
    MessageCreate,
    MessageUpdate,
    MessageResponse
)
from app.services import message_service


router = APIRouter(
    prefix="/messages",
    tags=["Messages"]
)


# Create a message
@router.post(
    "/",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED
)
def create_message(
    message: MessageCreate,
    db: Session = Depends(get_db)
):

    return message_service.create_message(
        db,
        message
    )


# Get all messages
@router.get("/", response_model=list[MessageResponse])
def get_all_messages(db: Session = Depends(get_db)):

    return message_service.get_all_messages(db)


# Get messages by conversation ID
@router.get(
    "/conversation/{conversation_id}",
    response_model=list[MessageResponse]
)
def get_messages_by_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):

    return message_service.get_messages_by_conversation(
        db,
        conversation_id
    )


# Get a message by ID
@router.get(
    "/{message_id}",
    response_model=MessageResponse
)
def get_message(
    message_id: int,
    db: Session = Depends(get_db)
):

    message = message_service.get_message(
        db,
        message_id
    )

    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found"
        )

    return message


# Update a message
@router.put(
    "/{message_id}",
    response_model=MessageResponse
)
def update_message(
    message_id: int,
    message: MessageUpdate,
    db: Session = Depends(get_db)
):

    updated_message = message_service.update_message(
        db,
        message_id,
        message
    )

    if not updated_message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found"
        )

    return updated_message


# Delete a message
@router.delete("/{message_id}")
def delete_message(
    message_id: int,
    db: Session = Depends(get_db)
):

    deleted_message = message_service.delete_message(
        db,
        message_id
    )

    if not deleted_message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found"
        )

    return {"message": "Message deleted successfully"}