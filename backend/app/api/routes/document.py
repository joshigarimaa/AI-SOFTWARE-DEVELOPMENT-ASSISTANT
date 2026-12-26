
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.document import (
    DocumentCreate,
    DocumentUpdate,
    DocumentResponse
)
from app.services import document_service


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)


# Create a document
@router.post(
    "/",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_document(
    document: DocumentCreate,
    db: Session = Depends(get_db)
):

    return document_service.create_document(db, document)


# Get all documents
@router.get("/", response_model=list[DocumentResponse])
def get_all_documents(db: Session = Depends(get_db)):

    return document_service.get_all_documents(db)


# Get documents by repository ID
@router.get(
    "/repository/{repository_id}",
    response_model=list[DocumentResponse]
)
def get_documents_by_repository(
    repository_id: int,
    db: Session = Depends(get_db)
):

    return document_service.get_documents_by_repository(
        db,
        repository_id
    )


# Get a document by ID
@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: int,
    db: Session = Depends(get_db)
):

    document = document_service.get_document(db, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    return document


# Update a document
@router.put("/{document_id}", response_model=DocumentResponse)
def update_document(
    document_id: int,
    document: DocumentUpdate,
    db: Session = Depends(get_db)
):

    updated_document = document_service.update_document(
        db,
        document_id,
        document
    )

    if not updated_document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    return updated_document


# Delete a document
@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db)
):

    deleted_document = document_service.delete_document(
        db,
        document_id
    )

    if not deleted_document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    return {"message": "Document deleted successfully"}
