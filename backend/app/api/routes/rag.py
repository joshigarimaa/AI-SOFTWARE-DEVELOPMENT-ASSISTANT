
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.database.models.document import Document

from app.rag.ingestion import ingest_document
from app.rag.github_ingestion import ingest_github_file
from app.rag.retrieval import retrieve_similar_chunks
from app.rag.vector_store import get_chunks_by_document
from app.rag.qa_service import answer_question


router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


# Request schema for semantic search
class RAGSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


# Request schema for RAG question answering
class RAGQuestionRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


# Request schema for GitHub file ingestion
class GitHubIngestionRequest(BaseModel):
    repo_name: str = Field(min_length=1)
    file_path: str = Field(min_length=1)


# POST /rag/github/ingest
@router.post("/github/ingest")
def ingest_github_document(
    request: GitHubIngestionRequest,
    db: Session = Depends(get_db)
):
    try:
        return ingest_github_file(
            db=db,
            repo_name=request.repo_name,
            file_path=request.file_path
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# POST /rag/ingest/{document_id}
@router.post("/ingest/{document_id}")
def ingest_document_api(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = (
        db.query(Document)
        .filter(Document.id == document_id)
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    try:
        return ingest_document(
            db=db,
            document_id=document.id,
            file_path=document.file_path
        )

    except (FileNotFoundError, NotADirectoryError) as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# POST /rag/search
@router.post("/search")
def search_documents(
    request: RAGSearchRequest,
    db: Session = Depends(get_db)
):
    try:
        results = retrieve_similar_chunks(
            db=db,
            query=request.query,
            top_k=request.top_k
        )

        return {
            "query": request.query,
            "total_results": len(results),
            "results": results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# GET /rag/documents/{document_id}/chunks
@router.get("/documents/{document_id}/chunks")
def get_document_chunks(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = (
        db.query(Document)
        .filter(Document.id == document_id)
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    chunks = get_chunks_by_document(
        db=db,
        document_id=document_id
    )

    return {
        "document_id": document_id,
        "total_chunks": len(chunks),
        "chunks": [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "file_path": chunk.file_path
            }
            for chunk in chunks
        ]
    }


# POST /rag/ask
@router.post("/ask")
def ask_question(
    request: RAGQuestionRequest,
    db: Session = Depends(get_db)
):
    try:
        return answer_question(
            db=db,
            question=request.question,
            top_k=request.top_k
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
