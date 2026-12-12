#!/usr/bin/env python3
import argparse
import json
import re
import sys
from pathlib import Path

class TaskValidationError(Exception):
    """Raised when a task description is invalid."""

SUPPORTED_TASK_TYPES = {
    "text_generation",
    "image_generation",
}

SUPPORTED_MODELS = {
    "Qwen/Qwen3-4B",
    "stabilityai/stable-diffusion-xl-base-1.0"
}

def require_object(value, name):
    if not isinstance(value, dict):
        raise TaskValidationError(f"'{name}' must be a JSON object.")
    return value

def require_string(value, name):
    if not isinstance(value, str) or not value.strip():
        raise TaskValidationError(f"'{name}' must be a non-empty string.")
    return value

def require_integer(value, name, enforce_positive = False):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TaskValidationError(f"'{name}' must be an integer.")
    if enforce_positive and value < 0:
        raise TaskValidationError(f"'{name}' must be a positive integer.")

def check_allowed_fields(data, allowed, name):
    unexpected = set(data.keys()) - set(allowed)
    if unexpected:
        fields = ", ".join(sorted(unexpected))
        raise TaskValidationError(f"Unexpected field(s) in '{name}': {fields}")

def multi_prompt(input_data):
    prompts = input_data.get("prompt")
    if isinstance(prompts, str):
        prompts = [ prompts ]
    if not isinstance(prompts, list):
        raise TaskValidationError("'input.prompt' must be a non-empty list or a string.")
    for index, prompt in enumerate(prompts):
       require_string(prompt, f"input.prompts[{index}]")


def validate_task(task):
    task = require_object(task, "task")
    required_fields = {
        "schema_version",
        "task_id",
        "task_type",
        "model",
        "input",
        "parameters",
        "gcp_config"
    }
    missing = required_fields - set(task.keys())
    if missing:
        fields = ", ".join(sorted(missing))
        raise TaskValidationError(f"Missing required field(s): {fields}")
    check_allowed_fields(
        task,
        required_fields,
        "task"
    )
    # Schema version
    if task["schema_version"] != 1:
        raise TaskValidationError("Unsupported schema_version. Expected version 1.")
    # Task ID
    task_id = require_string(
        task["task_id"],
        "task_id"
    )
    # Task type
    task_type = require_string(
        task["task_type"],
        "task_type"
    )
    if task_type not in SUPPORTED_TASK_TYPES:
        raise TaskValidationError(f"Unsupported task_type: '{task_type}'. ", f"Supported types: {', '.join(sorted(SUPPORTED_TASK_TYPES))}")
    # Model
    model = require_string(
        task["model"],
        "model"
    )

    # Input
    input_data = require_object(
        task["input"],
        "input"
    )
    if task_type == "text_generation":
        check_allowed_fields(input_data, {"prompt"},"input")
        multi_prompt(input_data)
    elif task_type == "image_generation":
        check_allowed_fields(input_data, {"prompt"}, "input")
        multi_prompt(input_data)

    # Parameters

    parameters = require_object(
        task["parameters"],
        "parameters"
    )

    if task_type == "text_generation":

        if "max_new_tokens" in parameters:
            require_integer(
                parameters["max_new_tokens"],
                "parameters.max_new_tokens"
                , enforce_positive = True
            )

        if "temperature" in parameters:
            temperature = parameters["temperature"]

            if (
                isinstance(temperature, bool)
                or not isinstance(temperature, (int, float))
                or not 0 <= temperature <= 1
            ):
                raise TaskValidationError(
                    "parameters.temperature must be between 0 and 1."
                )

    elif task_type == "image_generation":

        for field in ("width", "height", "steps", "images_per_prompt"):
            if field in parameters:
                require_integer(
                    parameters[field],
                    f"parameters.{field}"
                    , enforce_positive = True
                )

    # Execution

    gcp_config = require_object(
        task["gcp_config"],
        "gcp_config"
    )

    check_allowed_fields(
        gcp_config,
        {"machine_profile", "max_runtime_seconds"},
        "gcp_config"
    )

    require_string(
        gcp_config.get("machine_profile"),
        "execution.machine_profile"
    )

    require_integer(
        gcp_config.get("max_runtime_seconds"),
        "execution.max_runtime_seconds"
        , enforce_positive = True
    )

    return task



def display_task_summary(task):

    print()
    print("=" * 60)
    print("AI EXPERIMENT TASK")
    print("=" * 60)

    print(f"Task ID:       {task['task_id']}")
    print(f"Task type:     {task['task_type']}")
    print(f"Model:         {task['model']}")
    print(f"Machine:       {task['gcp_config']['machine_profile']}")
    print(f"Max runtime:   {task['gcp_config']['max_runtime_seconds']} seconds")

    print()
    print("Parameters:")
    for name, value in task["parameters"].items():
        print(f"  {name}: {value}")

    print()
    print("=" * 60)
    print("VALIDATION SUCCESSFUL")
    print("Execution is not implemented yet.")
    print("=" * 60)
    print()


def main():

    parser = argparse.ArgumentParser(
        description="GCP Custom AI hub"
    )

    parser.add_argument(
        "task_file",
        type=Path,
        help="Path to the JSON task description"
    )

    args = parser.parse_args()

    if not args.task_file.is_file():
        print(
            f"ERROR: Task file not found: {args.task_file}",
            file=sys.stderr
        )

        return 1

    try:

        with args.task_file.open(
            "r",
            encoding="utf-8"
        ) as file:

            task = json.load(file)

        task = validate_task(task)

        display_task_summary(task)

        return 0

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

    except OSError as error:

        print(
            f"ERROR: Unable to read task file: {error}",
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":
    sys.exit(main())