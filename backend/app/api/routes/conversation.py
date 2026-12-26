from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse
)
from app.services import conversation_service


router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"]
)


# Create a conversation
@router.post(
    "/",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_conversation(
    conversation: ConversationCreate,
    db: Session = Depends(get_db)
):

    return conversation_service.create_conversation(
        db,
        conversation
    )


# Get all conversations
@router.get("/", response_model=list[ConversationResponse])
def get_all_conversations(db: Session = Depends(get_db)):

    return conversation_service.get_all_conversations(db)


# Get conversations by user ID
@router.get(
    "/user/{user_id}",
    response_model=list[ConversationResponse]
)
def get_conversations_by_user(
    user_id: str,
    db: Session = Depends(get_db)
):

    return conversation_service.get_conversations_by_user(
        db,
        user_id
    )


# Get a conversation by ID
@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse
)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):

    conversation = conversation_service.get_conversation(
        db,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return conversation


# Update a conversation
@router.put(
    "/{conversation_id}",
    response_model=ConversationResponse
)
def update_conversation(
    conversation_id: int,
    conversation: ConversationUpdate,
    db: Session = Depends(get_db)
):

    updated_conversation = conversation_service.update_conversation(
        db,
        conversation_id,
        conversation
    )

    if not updated_conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return updated_conversation


# Delete a conversation
@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):

    deleted_conversation = conversation_service.delete_conversation(
        db,
        conversation_id
    )

    if not deleted_conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return {"message": "Conversation deleted successfully"}