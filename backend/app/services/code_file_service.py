
from sqlalchemy.orm import Session

from app.database.models.code_file import CodeFile
from app.schemas.code_file import CodeFileCreate, CodeFileUpdate


# Create a code file
def create_code_file(db: Session, code_file: CodeFileCreate):

    db_code_file = CodeFile(**code_file.model_dump())

    db.add(db_code_file)
    db.commit()
    db.refresh(db_code_file)

    return db_code_file


# Get a code file by ID
def get_code_file(db: Session, code_file_id: int):

    return db.query(CodeFile).filter(
        CodeFile.id == code_file_id
    ).first()


# Get all code files
def get_all_code_files(db: Session):

    return db.query(CodeFile).all()


# Get code files by repository ID
def get_code_files_by_repository(db: Session, repository_id: int):

    return db.query(CodeFile).filter(
        CodeFile.repository_id == repository_id
    ).all()


# Update a code file
def update_code_file(
    db: Session,
    code_file_id: int,
    code_file_data: CodeFileUpdate
):

    db_code_file = get_code_file(db, code_file_id)

    if not db_code_file:
        return None

    update_data = code_file_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_code_file, key, value)

    db.commit()
    db.refresh(db_code_file)

    return db_code_file


# Delete a code file
def delete_code_file(db: Session, code_file_id: int):

    db_code_file = get_code_file(db, code_file_id)

    if not db_code_file:
        return None

    db.delete(db_code_file)
    db.commit()

    return db_code_file
