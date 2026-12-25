from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services import repository_service
from app.schemas.repository import (
    RepositoryCreate,
    RepositoryUpdate,
    RepositoryResponse
)


router = APIRouter(
    prefix="/repositories",
    tags=["Repositories"]
)


# Create repository
@router.post(
    "/",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED
)
def create_repository(
    repository_data: RepositoryCreate,
    db: Session = Depends(get_db)
):
    return repository_service.create_repository(
        db,
        repository_data.model_dump()
    )


# Get all repositories
@router.get(
    "/",
    response_model=List[RepositoryResponse]
)
def get_all_repositories(db: Session = Depends(get_db)):

    return repository_service.get_all_repositories(db)


# Get repository by ID
@router.get(
    "/{repository_id}",
    response_model=RepositoryResponse
)
def get_repository(
    repository_id: int,
    db: Session = Depends(get_db)
):
    repository = repository_service.get_repository(
        db,
        repository_id
    )

    if not repository:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found"
        )

    return repository


# Update repository
@router.put(
    "/{repository_id}",
    response_model=RepositoryResponse
)
def update_repository(
    repository_id: int,
    update_data: RepositoryUpdate,
    db: Session = Depends(get_db)
):
    repository = repository_service.update_repository(
        db,
        repository_id,
        update_data.model_dump(exclude_unset=True)
    )

    if not repository:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found"
        )

    return repository


# Delete repository
@router.delete("/{repository_id}")
def delete_repository(
    repository_id: int,
    db: Session = Depends(get_db)
):
    deleted = repository_service.delete_repository(
        db,
        repository_id
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found"
        )

    return {
        "message": "Repository deleted successfully"
    }