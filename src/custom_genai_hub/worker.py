#!/usr/bin/env python3

import json
import os
import sys

from datetime import datetime, timezone
from pathlib import Path

from .json_validator import validate_task, TaskValidationError, display_task_summary

# Output directory is supplied by the environment.
OUTPUT_ROOT = os.environ.get("OUTPUT_DIR")
if OUTPUT_ROOT is None:
    raise Exception('Error: environment variable OUTPUT_DIR must be defined.')


def main():

    if len(sys.argv) != 2:
        print(
            "Usage: python worker.py <task.json>",
            file=sys.stderr
        )
        return 1

    task_path = Path(sys.argv[1])

    if not task_path.is_file():
        print(
            f"ERROR: Task file not found: {task_path}",
            file=sys.stderr
        )
        return 1

    print("[INFO] Worker started")
    print(f"[INFO] Reading task: {task_path}")

    try:

        with task_path.open("r", encoding="utf-8") as file:
            task = json.load(file)

        task = validate_task(task)

    except json.JSONDecodeError as error:

        print(
            f"ERROR: Invalid JSON: {error}",
            file=sys.stderr
        )
        return 1

    except TaskValidationError as error:

        print(
            f"ERROR: Invalid task: {error}",
            file=sys.stderr
        )
        return 1

    display_task_summary(task)

    task_output_dir = Path(OUTPUT_ROOT) / task["task_id"]
 
    task_output_dir.mkdir(
        parents=True,
        exist_ok=True
    )
    # This is a test result, not actual AI inference.
    result = {
        "task_id": task["task_id"],
        "task_type": task["task_type"],
        "model": task["model"],
        "status": "container_test_success",
        "message": (
            "The Docker worker executed successfully. "
            "Actual model inference is not implemented yet."
        ),
        "parameters": task["parameters"],
        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    result_path = task_output_dir / "result.json"

    temporary_path = task_output_dir / "result.json.tmp"

    with temporary_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            result,
            file,
            indent=2
        )

    # Atomic replacement: avoid leaving a partially written result.
    temporary_path.replace(result_path)

    print(f"[INFO] Result written to: {result_path}")
    print("[INFO] Worker completed successfully")

    return 0


if __name__ == "__main__":
    sys.exit(main())
