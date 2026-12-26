
from sqlalchemy.orm import Session

from app.database.models.document import Document
from app.schemas.document import DocumentCreate, DocumentUpdate


# Create a document
def create_document(db: Session, document: DocumentCreate):

    db_document = Document(**document.model_dump())

    db.add(db_document)
    db.commit()
    db.refresh(db_document)

    return db_document


# Get a document by ID
def get_document(db: Session, document_id: int):

    return db.query(Document).filter(
        Document.id == document_id
    ).first()


# Get all documents
def get_all_documents(db: Session):

    return db.query(Document).all()


# Get documents by repository ID
def get_documents_by_repository(db: Session, repository_id: int):

    return db.query(Document).filter(
        Document.repository_id == repository_id
    ).all()


# Update a document
def update_document(
    db: Session,
    document_id: int,
    document_data: DocumentUpdate
):

    db_document = get_document(db, document_id)

    if not db_document:
        return None

    update_data = document_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_document, key, value)

    db.commit()
    db.refresh(db_document)

    return db_document


# Delete a document
def delete_document(db: Session, document_id: int):

    db_document = get_document(db, document_id)

    if not db_document:
        return None

    db.delete(db_document)
    db.commit()

    return db_document
