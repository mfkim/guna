#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
ENV_FILE="${ENV_FILE:-${REPO_ROOT}/.env.gcp}"

load_env_file() {
  local file="$1" line key val
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
    key="${line%%=*}"
    val="${line#*=}"
    key="${key#"${key%%[![:space:]]*}"}"
    key="${key%"${key##*[![:space:]]}"}"
    if [[ ${#val} -ge 2 && ( ( "${val:0:1}" == '"' && "${val: -1}" == '"' ) || ( "${val:0:1}" == "'" && "${val: -1}" == "'" ) ) ]]; then
      val="${val:1:${#val}-2}"
    fi
    export "${key}=${val}"
  done < "$file"
}

if [ -f "$ENV_FILE" ]; then
  load_env_file "$ENV_FILE"
fi

: "${GCP_PROJECT_ID:?GCP_PROJECT_ID is required (set it in .env.gcp)}"
if [ "$GCP_PROJECT_ID" = "your-gcp-project-id" ]; then
  echo "error: please replace GCP_PROJECT_ID in ${ENV_FILE} with your real GCP project ID" >&2
  exit 1
fi

GCP_REGION="${GCP_REGION:-asia-northeast3}"
AR_REPO="${AR_REPO:-guna}"
CLOUDSQL_INSTANCE="${CLOUDSQL_INSTANCE:-guna-pg}"
CLOUDSQL_DB_VERSION="${CLOUDSQL_DB_VERSION:-POSTGRES_17}"
CLOUDSQL_TIER="${CLOUDSQL_TIER:-db-f1-micro}"
DB_NAME="${DB_NAME:-guna}"
DB_USER="${DB_USER:-guna}"
DB_SECRET_NAME="${DB_SECRET_NAME:-guna-database-url}"
JWT_SECRET_NAME="${JWT_SECRET_NAME:-guna-jwt-secret}"
RUNTIME_SA_NAME="${RUNTIME_SA_NAME:-guna-runtime}"
SCHEDULER_SA_NAME="${SCHEDULER_SA_NAME:-guna-scheduler}"

RUNTIME_SA_EMAIL="${RUNTIME_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
SCHEDULER_SA_EMAIL="${SCHEDULER_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"

echo "[bootstrap] project=${GCP_PROJECT_ID} region=${GCP_REGION}"
gcloud config set project "$GCP_PROJECT_ID" >/dev/null

echo "[bootstrap] 1/5 enabling required GCP APIs..."
gcloud services enable \
  run.googleapis.com \
  sqladmin.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  cloudscheduler.googleapis.com \
  cloudbuild.googleapis.com \
  iam.googleapis.com

echo "[bootstrap] 2/5 ensuring Artifact Registry repository (${AR_REPO})..."
if ! gcloud artifacts repositories describe "$AR_REPO" --location="$GCP_REGION" >/dev/null 2>&1; then
  gcloud artifacts repositories create "$AR_REPO" \
    --repository-format=docker \
    --location="$GCP_REGION" \
    --description="guna (구나) container images"
else
  echo "  -> already exists"
fi

echo "[bootstrap] 3/5 ensuring Cloud SQL PostgreSQL instance (${CLOUDSQL_INSTANCE})..."
if ! gcloud sql instances describe "$CLOUDSQL_INSTANCE" >/dev/null 2>&1; then
  gcloud sql instances create "$CLOUDSQL_INSTANCE" \
    --database-version="$CLOUDSQL_DB_VERSION" \
    --edition=ENTERPRISE \
    --tier="$CLOUDSQL_TIER" \
    --region="$GCP_REGION" \
    --storage-auto-increase \
    --backup-start-time=19:00 \
    --retained-backups-count=7
else
  echo "  -> instance already exists"
fi

if ! gcloud sql databases describe "$DB_NAME" --instance="$CLOUDSQL_INSTANCE" >/dev/null 2>&1; then
  gcloud sql databases create "$DB_NAME" --instance="$CLOUDSQL_INSTANCE"
else
  echo "  -> database '${DB_NAME}' already exists"
fi

CONNECTION_NAME="$(gcloud sql instances describe "$CLOUDSQL_INSTANCE" --format="value(connectionName)")"

echo "[bootstrap] 4/5 ensuring DB user & Secret Manager secrets (${DB_SECRET_NAME}, ${JWT_SECRET_NAME})..."
if ! gcloud secrets describe "$DB_SECRET_NAME" >/dev/null 2>&1; then
  DB_PASS="$(openssl rand -hex 24)"
  if gcloud sql users list --instance="$CLOUDSQL_INSTANCE" --format="value(name)" | grep -Fxq "$DB_USER"; then
    gcloud sql users set-password "$DB_USER" \
      --instance="$CLOUDSQL_INSTANCE" \
      --password="$DB_PASS"
  else
    gcloud sql users create "$DB_USER" \
      --instance="$CLOUDSQL_INSTANCE" \
      --password="$DB_PASS"
  fi

  DATABASE_URL_VALUE="postgresql://${DB_USER}:${DB_PASS}@/${DB_NAME}?host=/cloudsql/${CONNECTION_NAME}"
  printf '%s' "$DATABASE_URL_VALUE" | gcloud secrets create "$DB_SECRET_NAME" \
    --replication-policy="automatic" \
    --data-file=-
  echo "  -> created DB user '${DB_USER}' and stored secret '${DB_SECRET_NAME}'"
else
  echo "  -> secret '${DB_SECRET_NAME}' already exists (skipping password rotation)"
fi

if ! gcloud secrets describe "$JWT_SECRET_NAME" >/dev/null 2>&1; then
  JWT_SECRET_VALUE="$(openssl rand -hex 48)"
  printf '%s' "$JWT_SECRET_VALUE" | gcloud secrets create "$JWT_SECRET_NAME" \
    --replication-policy="automatic" \
    --data-file=-
  echo "  -> created JWT signing secret '${JWT_SECRET_NAME}'"
else
  echo "  -> secret '${JWT_SECRET_NAME}' already exists (skipping rotation)"
fi

echo "[bootstrap] 5/5 ensuring service accounts & IAM bindings..."
if ! gcloud iam service-accounts describe "$RUNTIME_SA_EMAIL" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$RUNTIME_SA_NAME" \
    --display-name="guna Cloud Run runtime service account"
fi

if ! gcloud iam service-accounts describe "$SCHEDULER_SA_EMAIL" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$SCHEDULER_SA_NAME" \
    --display-name="guna Cloud Scheduler invoker service account"
fi

gcloud projects add-iam-policy-binding "$GCP_PROJECT_ID" \
  --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
  --role="roles/cloudsql.client" \
  --condition=None >/dev/null

gcloud secrets add-iam-policy-binding "$DB_SECRET_NAME" \
  --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
  --role="roles/secretmanager.secretAccessor" >/dev/null

gcloud secrets add-iam-policy-binding "$JWT_SECRET_NAME" \
  --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
  --role="roles/secretmanager.secretAccessor" >/dev/null

echo ""
echo "[bootstrap] DONE"
echo "  Connection Name : ${CONNECTION_NAME}"
echo "  Runtime SA      : ${RUNTIME_SA_EMAIL}"
echo "  Scheduler SA    : ${SCHEDULER_SA_EMAIL}"
echo "  Next step       : ./deploy/gcp/deploy.sh"
