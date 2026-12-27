
import pytest

from app.mcp import server


# ---------------------------------
# SEARCH CODE VALIDATION
# ---------------------------------

@pytest.mark.parametrize(
    "query",
    ["", "   ", None]
)
def test_search_code_rejects_empty_query(query):

    result = server.search_code(query)

    assert "error" in result
    assert result["error"] == "Search query cannot be empty."


@pytest.mark.parametrize(
    "top_k",
    [0, -1, 21, 100]
)
def test_search_code_rejects_invalid_top_k(top_k):

    result = server.search_code(
        query="repository ingestion",
        top_k=top_k
    )

    assert "error" in result
    assert result["error"] == "top_k must be between 1 and 20."


# ---------------------------------
# ASK CODEBASE VALIDATION
# ---------------------------------

@pytest.mark.parametrize(
    "question",
    ["", "   ", None]
)
def test_ask_codebase_rejects_empty_question(question):

    result = server.ask_codebase(question)

    assert "error" in result
    assert result["error"] == "Question cannot be empty."


@pytest.mark.parametrize(
    "top_k",
    [0, -1, 21, 100]
)
def test_ask_codebase_rejects_invalid_top_k(top_k):

    result = server.ask_codebase(
        question="How does RAG work?",
        top_k=top_k
    )

    assert "error" in result
    assert result["error"] == "top_k must be between 1 and 20."


# ---------------------------------
# TYPE VALIDATION
# ---------------------------------

@pytest.mark.parametrize(
    "top_k",
    ["5", 2.5, True, None]
)
def test_search_code_rejects_non_integer_top_k(top_k):

    result = server.search_code(
        query="repository ingestion",
        top_k=top_k
    )

    assert "error" in result
    assert result["error"] == "top_k must be an integer."


@pytest.mark.parametrize(
    "top_k",
    ["5", 2.5, True, None]
)
def test_ask_codebase_rejects_non_integer_top_k(top_k):

    result = server.ask_codebase(
        question="How does RAG work?",
        top_k=top_k
    )

    assert "error" in result
    assert result["error"] == "top_k must be an integer."



# ---------------------------------
# DATABASE SESSION CLEANUP TESTS
# ---------------------------------

class FakeDatabaseSession:

    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def test_search_code_closes_database_session(monkeypatch):

    from app.database import session
    from app.rag import retrieval

    fake_db = FakeDatabaseSession()

    monkeypatch.setattr(
        session,
        "SessionLocal",
        lambda: fake_db
    )

    monkeypatch.setattr(
        retrieval,
        "retrieve_similar_chunks",
        lambda **kwargs: [
            {
                "chunk_id": 1,
                "document_id": 1,
                "content": "Test code",
                "file_path": "test.py",
                "similarity": 0.9
            }
        ]
    )

    result = server.search_code("test query")

    assert result["total_results"] == 1
    assert fake_db.closed is True


def test_search_code_closes_session_after_error(monkeypatch):

    from app.database import session
    from app.rag import retrieval

    fake_db = FakeDatabaseSession()

    monkeypatch.setattr(
        session,
        "SessionLocal",
        lambda: fake_db
    )

    def raise_error(**kwargs):
        raise RuntimeError("Database error")

    monkeypatch.setattr(
        retrieval,
        "retrieve_similar_chunks",
        raise_error
    )

    result = server.search_code("test query")

    assert "error" in result
    assert fake_db.closed is True


def test_ask_codebase_closes_database_session(monkeypatch):

    from app.database import session
    from app.rag import qa_service

    fake_db = FakeDatabaseSession()

    monkeypatch.setattr(
        session,
        "SessionLocal",
        lambda: fake_db
    )

    monkeypatch.setattr(
        qa_service,
        "answer_question",
        lambda **kwargs: {
            "question": "Test question",
            "answer": "Test answer",
            "sources": []
        }
    )

    result = server.ask_codebase("Test question")

    assert result["answer"] == "Test answer"
    assert fake_db.closed is True


def test_ask_codebase_closes_session_after_error(monkeypatch):

    from app.database import session
    from app.rag import qa_service

    fake_db = FakeDatabaseSession()

    monkeypatch.setattr(
        session,
        "SessionLocal",
        lambda: fake_db
    )

    def raise_error(**kwargs):
        raise RuntimeError("LLM error")

    monkeypatch.setattr(
        qa_service,
        "answer_question",
        raise_error
    )

    result = server.ask_codebase("Test question")

    assert "error" in result
    assert fake_db.closed is True
