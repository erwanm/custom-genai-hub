#!/usr/bin/env python3

import json
import os
import sys

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from google.cloud import storage


from .json_validator import validate_task, TaskValidationError, display_task_summary

# Output directory is supplied by the environment.
OUTPUT_ROOT = os.environ.get("OUTPUT_DIR")
if OUTPUT_ROOT is None:
    raise Exception('Error: environment variable OUTPUT_DIR must be defined.')



def download_task(bucket_name: str, blob_name: str):

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_name)
    task_json = blob.download_as_text(encoding="utf-8")
    return json.loads(task_json)

def upload_result(result_path: Path, bucket_name, blob_name):
    print(
        f"[INFO] Uploading result to "
        f"gs://{bucket_name}/{blob_name}"
    )
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_name)

    blob.upload_from_filename(
        str(result_path),
        content_type="application/json"
    )
    print("[INFO] GCS upload completed")



def main():

    if len(sys.argv) != 2:
        print(
            "Usage: python worker.py <task.json|gcs_uri>",
            file=sys.stderr
        )
        return 1

    task_path_or_gcs_uri = sys.argv[1]

    print("[INFO] Worker started")
    print(f"[INFO] Reading task: {task_path_or_gcs_uri}")

    bucket_name = None
    blob_name = None
    if task_path_or_gcs_uri.startswith('gs://'):
        parsed = urlparse(task_path_or_gcs_uri)
        if parsed.scheme != "gs" or not parsed.netloc or not parsed.path:
            raise ValueError(
                "GCS_TASK_URI must look like gs://bucket/path/to/task.json"
            )
        bucket_name = parsed.netloc
        blob_name = parsed.path.lstrip("/")
        print(f"[INFO] Downloading task from: {task_path_or_gcs_uri}")
        task = download_task(bucket_name, blob_name)
    else:
        task_path = Path(task_path_or_gcs_uri)
        if not task_path.is_file():
            print(
                f"ERROR: Task file not found: {task_path}",
                file=sys.stderr
            )
            return 1
        print(f"[INFO] Reading local task: {task_path}")
        with task_path.open("r", encoding="utf-8") as file:
            task = json.load(file)

    try:

        task = validate_task(task)

    except json.JSONDecodeError as error:

        print(
            f"ERROR: Invalid JSON: {error}",
            file=sys.stderr
        )
        return 1

    except (ValueError, TaskValidationError) as error:

        print(
            f"ERROR: Invalid task: {error}",
            file=sys.stderr
        )
        return 1

    except Exception as error:

        print(
            f"ERROR: Could not load task: {error}",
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
    print(f"[INFO] Result written locally to: {result_path}")

    if bucket_name is not None and blob_name is not None:
        try:
            upload_result(result_path, bucket_name, blob_name)
        except Exception as error:
            print(
                f"ERROR: Could not upload result to GCS: {error}",
                file=sys.stderr
            )
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
