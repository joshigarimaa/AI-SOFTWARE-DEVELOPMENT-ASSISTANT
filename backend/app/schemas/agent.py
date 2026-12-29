from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentExecutionRequest(BaseModel):
    """Request schema for executing an AI agent through LangGraph."""

    model_config = ConfigDict(str_strip_whitespace=True)

    agent_type: Literal[
        "code_analysis",
        "debugging",
        "testing",
        "code_review",
        "documentation",
        "project_manager",
    ]

    task: str = Field(min_length=1)

    conversation_id: int | None = Field(default=None, ge=1)

    file_path: str | None = None

    error_message: str | None = None

    operation: str | None = None

    run_tests: bool = False

    test_path: str | None = None