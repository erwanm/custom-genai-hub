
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


## Artifact registry

### Check configured projets with gcloud


```
gcloud config get-value project
```

### Create a docker repo in Google Artifact registry

```
gcloud artifacts repositories create "$REPOSITORY" \
  --repository-format=docker \
  --location="$REGION" \
  --description="Personal AI Lab Docker images" \
  --project="$PROJECT_ID"
```

### Listing GAR repositories

```
gcloud artifacts repositories list \
  --location="$REGION" \
  --project="$PROJECT_ID"
```

### Writing permission

```
export MY_ACCOUNT="$(gcloud config get-value account)"

gcloud artifacts repositories add-iam-policy-binding "$REPOSITORY" \
  --location="$REGION" \
  --member="user:${MY_ACCOUNT}" \
  --role="roles/artifactregistry.writer" \
  --project="$PROJECT_ID"
```

### Docker authentication

```
gcloud auth configure-docker "${REGION}-docker.pkg.dev"
```

- makes Docker use gcloud credentials
- apparently the other option is to have a service account JSON key.


### Naming the image with fully qualified Google AR path

```
export IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY}/${IMAGE_NAME}:${IMAGE_TAG}"
echo "$IMAGE_URI"
podman tag custom_genai_hub:dev "$IMAGE_URI"
```

### Check machine type of the image

```
podman image inspect custom_genai_hub:dev --format '{{.Os}}/{{.Architecture}}'
```

- should give `linux/amd64`

### Push the image

```
podman push "$IMAGE_URI"
```

- This takes a long time the first time.


### Listing images on the GAR repo

```
gcloud artifacts docker images list \
  "${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY}" \
  --include-tags
```

### Create service account for the Google Batch worker

```
gcloud config set project "$PROJECT_ID"
gcloud iam service-accounts create ai-batch-worker \
  --display-name="AI Batch Worker" \
  --description="Service account for AI batch processing" \
  --project="$PROJECT_ID"
```


### Assign permision to download the image to this worker

```
export SA_EMAIL="ai-batch-worker@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud artifacts repositories add-iam-policy-binding "$REPOSITORY" \
  --location="$REGION" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/artifactregistry.reader" \
  --project="$PROJECT_ID"
```

### List permissions for the worker (service account)

```
gcloud projects get-iam-policy "$PROJECT_ID" \
  --flatten="bindings[].members" \
  --filter="bindings.members:serviceAccount:$SA_EMAIL" \
  --format="table(bindings.role)"
```


## Run a Cloud Batch job


### Init env vars

```
export PROJECT_ID="$(gcloud config get-value project)"
export REGION="europe-west4"
export REPOSITORY="genai"
export IMAGE_NAME="custom-genai-worker"
export IMAGE_TAG="v0.1"
export BUCKET="storage-$PROJECT_ID"
export SA_EMAIL="ai-batch-worker@${PROJECT_ID}.iam.gserviceaccount.com"

export IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY}/${IMAGE_NAME}:${IMAGE_TAG}"

echo "Project:   $PROJECT_ID"
echo "Region:    $REGION"
echo "Bucket:    $BUCKET"
echo "Image:     $IMAGE_URI"
echo "Worker SA: $SA_EMAIL"
```

### list my buckets

```
gcloud storage ls
gc=$(gcloud storage ls); echo ${gc##gs://} | tr -d '/'
```

### List a dir on the bucket

```
gcloud storage ls "gs://${BUCKET}/inputs/${TASK_ID}/"
```

### Upload a task to my bucket


```
export TASK_ID="text-experiment-001"
export TASK_GCS_PATH="inputs/${TASK_ID}/task.json"

gcloud storage cp \
  tasks/examples/text-basic.json \
  "gs://${BUCKET}/${TASK_GCS_PATH}"
```



### Submit a Google Batch config

(Create a batch config)

```
export JOB_NAME="my-attempt-$(date +%Y%m%d-%H%M%S)"
gcloud batch jobs submit "$JOB_NAME" \
  --location="$REGION" \
  --config=batch/first-attempt-cpu.json \
  --project="$PROJECT_ID"
```

### Monitor status of this job

```
gcloud batch jobs describe "$JOB_NAME" \
  --location="$REGION" \
  --project="$PROJECT_ID" \
  --format="yaml(name,status)"
```

### List my tasks

```
gcloud batch tasks list \
  --job="$JOB_NAME" \
  --location="$REGION" \
  --project="$PROJECT_ID"
```

### Find job id

```
export JOB_UID="$(
  gcloud batch jobs describe "$JOB_NAME" \
    --location="$REGION" \
    --project="$PROJECT_ID" \
    --format="value(uid)"
)"

echo "$JOB_UID"
```

### Read logs for job

```
gcloud logging read \
  "logName=projects/${PROJECT_ID}/logs/batch_task_logs AND labels.job_uid=${JOB_UID}" \
  --project="$PROJECT_ID" \
  --limit=100 \
  --format="value(textPayload)"
```
