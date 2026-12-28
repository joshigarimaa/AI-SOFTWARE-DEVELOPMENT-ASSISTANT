
import copy
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath

from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

# ---------------------------------
# CONFIGURATION
# ---------------------------------

BACKEND_ROOT = Path(__file__).resolve().parents[2]

TEST_TIMEOUT_SECONDS = 120
MAX_OUTPUT_CHARS = 20000

# Prevent overlapping pytest executions.
_RUN_LOCK = threading.Lock()

# Store the latest execution in memory.
_RESULT_LOCK = threading.Lock()
_LATEST_RESULT = None


# ---------------------------------
# HELPER FUNCTIONS
# ---------------------------------

def _utc_now():
    return datetime.now(UTC).isoformat()


def _to_text(value):
    if value is None:
        return ""

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return str(value)


def _validate_test_path(test_path):
    """
    Allow the complete backend test suite or one test_*.py file.
    """

    if not isinstance(test_path, str) or not test_path.strip():
        raise ValueError("Test path must be a non-empty string.")

    test_path = test_path.strip()

    windows_path = PureWindowsPath(test_path)

    if windows_path.is_absolute() or windows_path.drive:
        raise ValueError("Absolute test paths are not allowed.")

    normalized = test_path.replace("\\", "/")
    path_parts = normalized.split("/")

    if ".." in path_parts or test_path.startswith("-"):
        raise ValueError("Invalid test path.")

    if test_path == ".":
        return "."

    candidate = (BACKEND_ROOT / test_path).resolve()

    if not candidate.is_relative_to(BACKEND_ROOT.resolve()):
        raise ValueError(
            "Test path must remain inside the backend directory."
        )

    if not candidate.is_file():
        raise ValueError("The requested test file does not exist.")

    if candidate.suffix.lower() != ".py":
        raise ValueError("Only Python test files are allowed.")

    if not candidate.name.startswith("test_"):
        raise ValueError("Only files named test_*.py are allowed.")

    return str(candidate.relative_to(BACKEND_ROOT))


def _prepare_test_environment():
    """
    Verify test database configuration and force the subprocess
    to use the isolated test database.
    """

    test_config = dotenv_values(BACKEND_ROOT / ".env.test")
    prod_config = dotenv_values(BACKEND_ROOT / ".env")

    test_url = test_config.get("TEST_DATABASE_URL")
    prod_url = prod_config.get("DATABASE_URL")

    if not test_url or not prod_url:
        raise ValueError(
            "Test or production database configuration is missing."
        )

    try:
        test_parsed = make_url(test_url)
        prod_parsed = make_url(prod_url)
    except ArgumentError as error:
        raise ValueError(
            "Invalid database configuration."
        ) from error

    if not test_parsed.host or not prod_parsed.host:
        raise ValueError("Database host configuration is invalid.")

    if test_parsed.host == prod_parsed.host:
        raise ValueError(
            "Test and production databases must use different hosts."
        )

    if test_parsed.database != "neondb":
        raise ValueError("Unexpected test database name.")

    if test_parsed.drivername != "postgresql+psycopg2":
        raise ValueError("Unexpected test database driver.")

    environment = os.environ.copy()

    # Force application code in the subprocess to use the test database.
    environment["DATABASE_URL"] = test_url
    environment["TEST_DATABASE_URL"] = test_url

    return environment


def _parse_test_summary(output):
    """
    Extract pytest counts from its terminal summary.
    """

    summary = {
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "skipped": 0,
        "xfailed": 0,
        "xpassed": 0,
        "deselected": 0,
        "total": 0,
    }

    patterns = {
        "passed": r"\b(\d+)\s+passed\b",
        "failed": r"\b(\d+)\s+failed\b",
        "errors": r"\b(\d+)\s+errors?\b",
        "skipped": r"\b(\d+)\s+skipped\b",
        "xfailed": r"\b(\d+)\s+xfailed\b",
        "xpassed": r"\b(\d+)\s+xpassed\b",
        "deselected": r"\b(\d+)\s+deselected\b",
    }

    for key, pattern in patterns.items():
        match = re.search(
            pattern,
            output,
            flags=re.IGNORECASE
        )

        if match:
            summary[key] = int(match.group(1))

    summary["total"] = sum(
        summary[key]
        for key in (
            "passed",
            "failed",
            "errors",
            "skipped",
            "xfailed",
            "xpassed",
        )
    )

    return summary


def _limit_output(output):
    """
    Keep the returned output within MAX_OUTPUT_CHARS.
    """

    if len(output) <= MAX_OUTPUT_CHARS:
        return output, False

    marker = "[Earlier output truncated]\n"
    available_chars = MAX_OUTPUT_CHARS - len(marker)

    truncated_output = marker + output[-available_chars:]

    return truncated_output, True


def _save_result(result):
    global _LATEST_RESULT

    with _RESULT_LOCK:
        _LATEST_RESULT = copy.deepcopy(result)


# ---------------------------------
# RUN PYTEST
# ---------------------------------

def run_pytest(test_path="."):
    """
    Run the complete backend test suite or one approved test file.

    Uses the current Python interpreter and isolated test database.
    Does not execute arbitrary shell commands.
    """

    if not _RUN_LOCK.acquire(blocking=False):
        return {
            "status": "rejected",
            "error": "Another test execution is already running."
        }

    run_id = str(uuid.uuid4())

    started_at = _utc_now()
    start_time = time.monotonic()

    result_data = {
        "run_id": run_id,
        "status": "running",
        "test_path": test_path,
        "exit_code": None,
        "started_at": started_at,
        "finished_at": None,
        "duration_seconds": 0,
        "summary": {
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "xfailed": 0,
            "xpassed": 0,
            "deselected": 0,
            "total": 0,
        },
        "output": "",
        "output_truncated": False,
    }

    _save_result(result_data)

    try:
        validated_path = _validate_test_path(test_path)
        environment = _prepare_test_environment()

        command = [
            sys.executable,
            "-m",
            "pytest",
            "-v",
            "--tb=short",
            validated_path,
        ]

        completed = subprocess.run(
            command,
            cwd=str(BACKEND_ROOT),
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TEST_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )

        full_output = (
            _to_text(completed.stdout)
            + "\n"
            + _to_text(completed.stderr)
        )

        summary = _parse_test_summary(full_output)
        output, truncated = _limit_output(full_output)

        result_data.update({
            "status": (
                "passed" if completed.returncode == 0 else "failed"
            ),
            "exit_code": completed.returncode,
            "summary": summary,
            "output": output,
            "output_truncated": truncated,
        })

    except subprocess.TimeoutExpired as error:
        full_output = (
            _to_text(error.stdout)
            + "\n"
            + _to_text(error.stderr)
        )

        output, truncated = _limit_output(full_output)

        result_data.update({
            "status": "timed_out",
            "output": output,
            "output_truncated": truncated,
            "error": (
                f"Test execution exceeded "
                f"{TEST_TIMEOUT_SECONDS} seconds."
            ),
        })

    except (ValueError, OSError) as error:
        result_data.update({
            "status": "error",
            "error": str(error),
        })

    except Exception:  # noqa: BLE001
        # Preserve a safe fallback for unexpected test-runner failures.
        result_data.update({
            "status": "error",
            "error": "Unexpected test execution error.",
        })

    finally:
        result_data["finished_at"] = _utc_now()
        result_data["duration_seconds"] = round(
            time.monotonic() - start_time,
            2,
        )

        _save_result(result_data)
        _RUN_LOCK.release()

    return copy.deepcopy(result_data)


# ---------------------------------
# GET LATEST TEST RESULTS
# ---------------------------------

def get_test_results():
    """
    Return the latest test execution output and metadata.
    """

    with _RESULT_LOCK:
        if _LATEST_RESULT is None:
            return {
                "status": "not_started",
                "message": "No test execution has been performed yet.",
            }

        return copy.deepcopy(_LATEST_RESULT)


# ---------------------------------
# GET LATEST TEST SUMMARY
# ---------------------------------

def get_test_summary():
    """
    Return structured counts from the latest pytest execution.
    """

    with _RESULT_LOCK:
        if _LATEST_RESULT is None:
            return {
                "status": "not_started",
                "message": "No test execution has been performed yet.",
            }

        return {
            "run_id": _LATEST_RESULT["run_id"],
            "status": _LATEST_RESULT["status"],
            "duration_seconds": _LATEST_RESULT["duration_seconds"],
            "summary": copy.deepcopy(_LATEST_RESULT["summary"]),
        }
