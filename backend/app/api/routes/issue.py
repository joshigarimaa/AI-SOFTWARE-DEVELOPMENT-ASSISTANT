
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.issue import (
    IssueCreate,
    IssueUpdate,
    IssueResponse
)
from app.services import issue_service


router = APIRouter(
    prefix="/issues",
    tags=["Issues"]
)


# Create an issue
@router.post(
    "/",
    response_model=IssueResponse,
    status_code=status.HTTP_201_CREATED
)
def create_issue(
    issue: IssueCreate,
    db: Session = Depends(get_db)
):

    return issue_service.create_issue(db, issue)


# Get all issues
@router.get("/", response_model=list[IssueResponse])
def get_all_issues(db: Session = Depends(get_db)):

    return issue_service.get_all_issues(db)


# Get issues by repository ID
@router.get(
    "/repository/{repository_id}",
    response_model=list[IssueResponse]
)
def get_issues_by_repository(
    repository_id: int,
    db: Session = Depends(get_db)
):

    return issue_service.get_issues_by_repository(
        db,
        repository_id
    )


# Get an issue by ID
@router.get("/{issue_id}", response_model=IssueResponse)
def get_issue(
    issue_id: int,
    db: Session = Depends(get_db)
):

    issue = issue_service.get_issue(db, issue_id)

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    return issue


# Update an issue
@router.put("/{issue_id}", response_model=IssueResponse)
def update_issue(
    issue_id: int,
    issue: IssueUpdate,
    db: Session = Depends(get_db)
):

    updated_issue = issue_service.update_issue(
        db,
        issue_id,
        issue
    )

    if not updated_issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    return updated_issue


# Delete an issue
@router.delete("/{issue_id}")
def delete_issue(
    issue_id: int,
    db: Session = Depends(get_db)
):

    deleted_issue = issue_service.delete_issue(
        db,
        issue_id
    )

    if not deleted_issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    return {"message": "Issue deleted successfully"}
