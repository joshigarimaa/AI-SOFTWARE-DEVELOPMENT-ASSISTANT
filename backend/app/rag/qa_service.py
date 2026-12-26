
from sqlalchemy.orm import Session

from app.core.llm import llm
from app.rag.retrieval import retrieve_similar_chunks


def answer_question(
    db: Session,
    question: str,
    top_k: int = 5
):
    """
    Generate an answer using relevant code/documentation
    retrieved from the PostgreSQL vector database.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    # Step 1: Retrieve relevant chunks
    retrieved_chunks = retrieve_similar_chunks(
        db=db,
        query=question,
        top_k=top_k
    )

    # Filter out irrelevant chunks
    retrieved_chunks = [
        chunk for chunk in retrieved_chunks
        if chunk["similarity"] >= 0.20
    ]

    if not retrieved_chunks:
        return {
            "question": question,
            "answer": "I could not find relevant information in the indexed documents.",
            "sources": []
        }

    # Step 2: Build context from retrieved chunks
    context_parts = []

    for chunk in retrieved_chunks:
        context_parts.append(
            f"""
            Source: {chunk['file_path']}
            Content:
            {chunk['content']}
            """
        )

    context = "\n\n".join(context_parts)

    # Step 3: Prepare prompt
    prompt = f"""
    You are an AI software development assistant.

    Answer the user's question using only the
    provided code and documentation context.

    Instructions:
    - Be accurate and clear.
    - Do not invent information.
    - If the context does not contain the answer,
      clearly mention that.
    - Explain technical concepts in simple language.

    Context:
    {context}

    User Question:
    {question}

    Answer:
    """

    # Step 4: Generate answer using Groq
    response = llm.invoke(prompt)

    # Step 5: Prepare source references
    sources = [
        {
            "chunk_id": chunk["chunk_id"],
            "document_id": chunk["document_id"],
            "file_path": chunk["file_path"],
            "similarity": chunk["similarity"]
        }
        for chunk in retrieved_chunks
    ]

    return {
        "question": question,
        "answer": response.content,
        "sources": sources
    }
