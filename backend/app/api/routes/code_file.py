
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.code_file import (
    CodeFileCreate,
    CodeFileUpdate,
    CodeFileResponse
)
from app.services import code_file_service


router = APIRouter(
    prefix="/code-files",
    tags=["Code Files"]
)


# Create a code file
@router.post("/", response_model=CodeFileResponse, status_code=status.HTTP_201_CREATED)
def create_code_file(
    code_file: CodeFileCreate,
    db: Session = Depends(get_db)
):

    return code_file_service.create_code_file(db, code_file)


# Get all code files
@router.get("/", response_model=list[CodeFileResponse])
def get_all_code_files(db: Session = Depends(get_db)):

    return code_file_service.get_all_code_files(db)


# Get code files by repository ID
@router.get("/repository/{repository_id}", response_model=list[CodeFileResponse])
def get_code_files_by_repository(
    repository_id: int,
    db: Session = Depends(get_db)
):

    return code_file_service.get_code_files_by_repository(
        db,
        repository_id
    )


# Get a code file by ID
@router.get("/{code_file_id}", response_model=CodeFileResponse)
def get_code_file(
    code_file_id: int,
    db: Session = Depends(get_db)
):

    code_file = code_file_service.get_code_file(db, code_file_id)

    if not code_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Code file not found"
        )

    return code_file


# Update a code file
@router.put("/{code_file_id}", response_model=CodeFileResponse)
def update_code_file(
    code_file_id: int,
    code_file: CodeFileUpdate,
    db: Session = Depends(get_db)
):

    updated_code_file = code_file_service.update_code_file(
        db,
        code_file_id,
        code_file
    )

    if not updated_code_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Code file not found"
        )

    return updated_code_file


# Delete a code file
@router.delete("/{code_file_id}")
def delete_code_file(
    code_file_id: int,
    db: Session = Depends(get_db)
):

    deleted_code_file = code_file_service.delete_code_file(
        db,
        code_file_id
    )

    if not deleted_code_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Code file not found"
        )

    return {"message": "Code file deleted successfully"}
