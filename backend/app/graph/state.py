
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

    # Agent inputs
    file_path: NotRequired[str | None]
    error_message: NotRequired[str | None]
    operation: NotRequired[str | None]

    # Test execution request
    run_tests: NotRequired[bool]
    test_path: NotRequired[str | None]

    # Human-in-the-loop approval
    approval_id: NotRequired[int | None]
    approval_status: NotRequired[
        Literal["pending", "approved", "rejected", "expired"]
    ]

    # Test execution output
    test_execution_result: NotRequired[dict | None]

    # Agent output
    result: NotRequired[str | None]
    status: NotRequired[
        Literal[
            "pending",
            "running",
            "awaiting_approval",
            "completed",
            "failed",
            "rejected",
        ]
    ]
    error: NotRequired[str | None]
