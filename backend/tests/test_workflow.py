
import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from app.graph.workflow import build_agent_graph
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command


@pytest.fixture
def checkpointer():
    return InMemorySaver()


@pytest.fixture
def graph(checkpointer):
    return build_agent_graph(checkpointer=checkpointer)


@pytest.fixture
def initial_state():
    return {
        "task": "Analyze the existing tests and execute them if approved.",
        "agent_type": "testing",
        "file_path": "app/main.py",
        "run_tests": True,
        "test_path": ".",
        "conversation_history": [],
    }


def graph_config(thread_id="test-hitl-workflow"):
    return {"configurable": {"thread_id": thread_id}}


def test_approved_execution_runs_tests_only_after_resume(
    graph, initial_state
):
    async def run_test():
        fake_result = {
            "status": "passed",
            "run_id": "test-run-1",
            "path": ".",
            "exit_code": 0,
            "summary": "All tests passed.",
            "output": "10 passed",
            "duration": 1.0,
        }

        with (
            patch(
                "app.graph.workflow.analyze_tests",
                new_callable=AsyncMock,
                return_value="Test analysis completed.",
            ),
            patch(
                "app.graph.workflow.run_pytest",
                return_value=fake_result,
            ) as run_tests,
        ):
            config = graph_config()

            paused = await graph.ainvoke(initial_state, config=config)

            assert run_tests.call_count == 0
            assert paused.get("__interrupt__")

            interrupt_data = paused["__interrupt__"][0].value

            assert interrupt_data["action_type"] == "run_tests"
            assert interrupt_data["test_path"] == "."

            completed = await graph.ainvoke(
                Command(
                    resume={
                        "approval_id": 101,
                        "status": "approved",
                    }
                ),
                config=config,
            )

            run_tests.assert_called_once_with(".")
            assert completed["approval_id"] == 101
            assert completed["approval_status"] == "approved"
            assert completed["status"] == "completed"
            assert completed["test_execution_result"] == fake_result

    asyncio.run(run_test())


@pytest.mark.parametrize("decision", ["rejected", "expired"])
def test_rejected_or_expired_execution_never_runs_tests(
    graph, initial_state, decision
):
    async def run_test():
        with (
            patch(
                "app.graph.workflow.analyze_tests",
                new_callable=AsyncMock,
                return_value="Test analysis completed.",
            ),
            patch(
                "app.graph.workflow.run_pytest",
            ) as run_tests,
        ):
            config = graph_config(f"test-hitl-{decision}")

            paused = await graph.ainvoke(initial_state, config=config)

            assert paused.get("__interrupt__")
            assert run_tests.call_count == 0

            completed = await graph.ainvoke(
                Command(
                    resume={
                        "approval_id": 102,
                        "status": decision,
                    }
                ),
                config=config,
            )

            run_tests.assert_not_called()
            assert completed["approval_id"] == 102
            assert completed["approval_status"] == decision
            assert completed["status"] == "rejected"
            assert completed["test_execution_result"] is None
            assert decision in completed["error"]

    asyncio.run(run_test())


def test_graph_does_not_execute_tests_without_run_tests(
    graph, initial_state
):
    async def run_test():
        initial_state["run_tests"] = False

        with (
            patch(
                "app.graph.workflow.analyze_tests",
                new_callable=AsyncMock,
                return_value="Test analysis completed.",
            ),
            patch(
                "app.graph.workflow.run_pytest",
            ) as run_tests,
        ):
            completed = await graph.ainvoke(
                initial_state,
                config=graph_config("test-hitl-no-request"),
            )

            run_tests.assert_not_called()
            assert completed["status"] == "completed"
            assert not completed.get("approval_id")
            assert not completed.get("test_execution_result")

    asyncio.run(run_test())


def test_resuming_completed_workflow_does_not_execute_tests_again(
    graph, initial_state
):
    async def run_test():
        fake_result = {
            "status": "passed",
            "run_id": "test-run-2",
            "path": ".",
            "exit_code": 0,
            "summary": "All tests passed.",
            "output": "10 passed",
            "duration": 1.0,
        }

        with (
            patch(
                "app.graph.workflow.analyze_tests",
                new_callable=AsyncMock,
                return_value="Test analysis completed.",
            ),
            patch(
                "app.graph.workflow.run_pytest",
                return_value=fake_result,
            ) as run_tests,
        ):
            config = graph_config("test-hitl-no-duplicate")

            paused = await graph.ainvoke(initial_state, config=config)
            assert paused.get("__interrupt__")

            first_result = await graph.ainvoke(
                Command(
                    resume={
                        "approval_id": 103,
                        "status": "approved",
                    }
                ),
                config=config,
            )

            assert first_result["status"] == "completed"
            run_tests.assert_called_once_with(".")

            snapshot = await graph.aget_state(config)
            assert not snapshot.next
            assert snapshot.values["test_execution_result"] == fake_result
            assert snapshot.values["approval_id"] == 103

    asyncio.run(run_test())
