
from typing import Literal, NotRequired, TypedDict


class ConversationMessage(TypedDict):
    """A single message from conversation history."""

    role: Literal["user", "assistant"]
    content: str


class AgentState(TypedDict):
    """Shared state passed between LangGraph nodes."""

    task: str
    agent_type: Literal[
        "code_analysis",
        "debugging",
        "testing",
        "code_review",
        "documentation",
        "project_manager",
    ]

    # Conversation memory
    conversation_history: NotRequired[list[ConversationMessage]]

    file_path: NotRequired[str | None]
    error_message: NotRequired[str | None]
    operation: NotRequired[str | None]

    run_tests: NotRequired[bool]
    test_path: NotRequired[str | None]

    result: NotRequired[str | None]
    status: NotRequired[
        Literal["pending", "running", "completed", "failed"]
    ]
    error: NotRequired[str | None]
