
# Notes


## Create an image with Podman

### List existing images

```
podman images
```

### Dockerfile

```
# use a basic Debian python image
FROM python:3.13-slim

# Install uv from the official docker image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Working directory
WORKDIR /app

# Copy dependency definitions
COPY pyproject.toml uv.lock README.md ./

# Copy source code
COPY src/ ./src/

# Install dependencies
RUN uv sync --frozen --no-dev

# Execute the Python module
# ENTRYPOINT	defines the container’s main executable	-> Arguments after the image name are passed to it
# whereas CMD	sets a default command or default arguments ->	A command supplied to docker run replaces it

ENTRYPOINT ["/app/.venv/bin/python", "-m", "custom_genai_hub.worker"]
```



### Build Docker image

```
podman build -t custom_genai_hub:dev .
```

- a `.dockerignore` is needed because when we build `.`, otherwise it sends the whole dir as context to podman, including `.venv`, etc.


### Run Docker image with mouting

```
podman run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --userns=keep-id \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/tasks/examples,target=/tasks,readonly" \
  --mount "type=bind,source=$PWD/output,target=/results" \
  --env OUTPUT_DIR=/results \
  custom_genai_hub:dev \
  /tasks/text-basic.json
```

- `--rm` removes the container when finished, otherwise by default it stays in the list of containers
- `--read-only` means inside the container the root filesystem is read only, otherwise anything can be done 
 - `--userns=keep-id` makes the output dir writable, otherwise it's owned by root

### Run interactively

```
podman run --rm -it \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --userns=keep-id \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/tasks/examples,target=/tasks,readonly" \
  --mount "type=bind,source=$PWD/output,target=/results" \
  --env OUTPUT_DIR=/results \
  --entrypoint /bin/sh \
  custom_genai_hub:dev
```

- `--interactive` for interactive, `--tty` for having a terminal

