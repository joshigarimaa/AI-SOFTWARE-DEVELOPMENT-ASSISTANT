
from sqlalchemy.orm import Session

from app.database.models.issue import Issue
from app.schemas.issue import IssueCreate, IssueUpdate


# Create an issue
def create_issue(db: Session, issue: IssueCreate):

    db_issue = Issue(**issue.model_dump())

    db.add(db_issue)
    db.commit()
    db.refresh(db_issue)

    return db_issue


# Get an issue by ID
def get_issue(db: Session, issue_id: int):

    return db.query(Issue).filter(
        Issue.id == issue_id
    ).first()


# Get all issues
def get_all_issues(db: Session):

    return db.query(Issue).all()


# Get issues by repository ID
def get_issues_by_repository(db: Session, repository_id: int):

    return db.query(Issue).filter(
        Issue.repository_id == repository_id
    ).all()


# Update an issue
def update_issue(
    db: Session,
    issue_id: int,
    issue_data: IssueUpdate
):

    db_issue = get_issue(db, issue_id)

    if not db_issue:
        return None

    update_data = issue_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_issue, key, value)

    db.commit()
    db.refresh(db_issue)

    return db_issue


# Delete an issue
def delete_issue(db: Session, issue_id: int):

    db_issue = get_issue(db, issue_id)

    if not db_issue:
        return None

    db.delete(db_issue)
    db.commit()

    return db_issue
