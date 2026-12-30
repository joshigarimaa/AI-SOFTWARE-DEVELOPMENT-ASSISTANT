
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes.agent_execution import router as agent_execution_router
from app.api.routes.agents import router as agents_router
from app.api.routes.approval import router as approval_router
from app.api.routes.auth import router as auth_router
from app.api.routes.code_file import router as code_file_router
from app.api.routes.conversation import router as conversation_router
from app.api.routes.document import router as document_router
from app.api.routes.github import router as github_router
from app.api.routes.health import router as health_router
from app.api.routes.issue import router as issue_router
from app.api.routes.message import router as message_router
from app.api.routes.rag import router as rag_router
from app.api.routes.rbac import router as rbac_router
from app.api.routes.repository import router as repository_router
from app.database.connection import engine
from app.graph.checkpointer import postgres_checkpointer
from app.graph.workflow import build_agent_graph

load_dotenv()

APP_NAME = os.getenv(
    "APP_NAME",
    "AI Software Development Assistant",
)

DEBUG = os.getenv("DEBUG", "False").lower() == "true"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application resources and the LangGraph checkpointer."""

    app.state.agent_graph = None

    if os.getenv("APP_ENV") == "test":
        yield
        return

    async with postgres_checkpointer() as checkpointer:
        app.state.agent_graph = build_agent_graph(
            checkpointer=checkpointer
        )
        yield


app = FastAPI(
    title=APP_NAME,
    description=(
        "An AI-powered assistant for software development "
        "using RAG, MCP, and AI Agents."
    ),
    version="1.0.0",
    debug=DEBUG,
    lifespan=lifespan,
)

app.include_router(agent_execution_router)
app.include_router(approval_router)
app.include_router(agents_router)
app.include_router(health_router)
app.include_router(github_router)
app.include_router(repository_router)
app.include_router(code_file_router)
app.include_router(document_router)
app.include_router(issue_router)
app.include_router(conversation_router)
app.include_router(message_router)
app.include_router(rag_router)
app.include_router(auth_router)
app.include_router(rbac_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to AI Software Development Assistant!",
        "status": "Running",
    }


@app.get("/database/health")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
            "message": "PostgreSQL connection successful",
        }

    except SQLAlchemyError as exc:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(exc),
        }
