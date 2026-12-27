from sqlalchemy.orm import Session
from app.database.models.repository import Repository


# Create repository
def create_repository(db: Session, repository_data: dict):

    repository = Repository(**repository_data)

    db.add(repository)
    db.commit()
    db.refresh(repository)

    return repository


# Get repository by ID
def get_repository(db: Session, repository_id: int):

    return db.query(Repository).filter(
        Repository.id == repository_id
    ).first()


# Get repository by GitHub full name
def get_repository_by_full_name(db: Session, full_name: str):

    return db.query(Repository).filter(
        Repository.full_name == full_name
    ).first()


# Get all repositories
def get_all_repositories(db: Session):

    return db.query(Repository).all()


# Update repository
def update_repository(db: Session, repository_id: int, update_data: dict):

    repository = get_repository(db, repository_id)

    if not repository:
        return None

    for key, value in update_data.items():
        setattr(repository, key, value)

    db.commit()
    db.refresh(repository)

    return repository


# Delete repository
def delete_repository(db: Session, repository_id: int):

    repository = get_repository(db, repository_id)

    if not repository:
        return False

    db.delete(repository)
    db.commit()

    return True