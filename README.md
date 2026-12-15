
# Custom GenAI Hub

## Install

```
uv sync
```

## Usage


```
uv run python src/custom_genai_hub/json_validator.py tasks/examples/text-basic.json 
```

```
export OUTPUT_DIR=$(pwd)
uv run python -m src.custom_genai_hub.worker tasks/examples/text-basic.json
```

### Build Docker image

```
podman build -t custom_genai_hub:dev .
```

### Run Docker image with mouting

```
podman run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/tasks/examples,target=/tasks,readonly" \
  --mount "type=bind,source=$PWD/output,target=/results" \
  --env OUTPUT_DIR=/results \
  custom_genai_hub:dev \
  /tasks/text-basic.json
```

### Docker image name in GAR

```
europe-west4-docker.pkg.dev/custom-genai-playground/genai/custom-genai-worker
```

