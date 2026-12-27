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
GCP_REGION="${GCP_REGION:-asia-northeast3}"
AR_REPO="${AR_REPO:-guna}"
CLOUDSQL_INSTANCE="${CLOUDSQL_INSTANCE:-guna-pg}"
DB_SECRET_NAME="${DB_SECRET_NAME:-guna-database-url}"
JWT_SECRET_NAME="${JWT_SECRET_NAME:-guna-jwt-secret}"
RUNTIME_SA_NAME="${RUNTIME_SA_NAME:-guna-runtime}"
SCHEDULER_SA_NAME="${SCHEDULER_SA_NAME:-guna-scheduler}"
API_SERVICE="${API_SERVICE:-guna-api}"
WEB_SERVICE="${WEB_SERVICE:-guna-web}"
MIGRATE_JOB="${MIGRATE_JOB:-guna-migrate}"
SYNC_JOB="${SYNC_JOB:-guna-weekly-sync}"
SCHEDULER_JOB="${SCHEDULER_JOB:-guna-weekly-sync-trigger}"
GUNA_API_TITLE="${GUNA_API_TITLE:-구나 (guna) API}"
GUNA_API_CORS_ORIGINS="${GUNA_API_CORS_ORIGINS:-[\"http://localhost:5173\"]}"
GUNA_API_REFRESH_COOKIE_SECURE="${GUNA_API_REFRESH_COOKIE_SECURE:-true}"
GUNA_API_REFRESH_COOKIE_SAMESITE="${GUNA_API_REFRESH_COOKIE_SAMESITE:-lax}"

TAG="${IMAGE_TAG:-$(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || date +%Y%m%d-%H%M%S)}"
REGISTRY_HOST="${GCP_REGION}-docker.pkg.dev"
API_IMAGE="${REGISTRY_HOST}/${GCP_PROJECT_ID}/${AR_REPO}/guna-api:${TAG}"
WEB_IMAGE="${REGISTRY_HOST}/${GCP_PROJECT_ID}/${AR_REPO}/guna-web:${TAG}"
RUNTIME_SA_EMAIL="${RUNTIME_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
SCHEDULER_SA_EMAIL="${SCHEDULER_SA_NAME}@${GCP_PROJECT_ID}.iam.gserviceaccount.com"

gcloud config set project "$GCP_PROJECT_ID" >/dev/null
CONNECTION_NAME="$(gcloud sql instances describe "$CLOUDSQL_INSTANCE" --format="value(connectionName)")"

echo "[deploy] tag=${TAG} project=${GCP_PROJECT_ID} region=${GCP_REGION}"

if [ "${SKIP_BUILD:-0}" = "1" ]; then
  echo "[deploy] 1-2/6 skipping Cloud Build (SKIP_BUILD=1, reusing tag=${TAG})..."
else
  echo "[deploy] 1/6 building & pushing API image via Cloud Build..."
  gcloud builds submit "$REPO_ROOT" \
    --region="$GCP_REGION" \
    --config="${REPO_ROOT}/deploy/gcp/cloudbuild-api.yaml" \
    --substitutions="_IMAGE=${API_IMAGE}"

  echo "[deploy] 2/6 building & pushing Web image via Cloud Build..."
  gcloud builds submit "$REPO_ROOT" \
    --region="$GCP_REGION" \
    --config="${REPO_ROOT}/deploy/gcp/cloudbuild-web.yaml" \
    --substitutions="_IMAGE=${WEB_IMAGE}"
fi

echo "[deploy] 3/6 deploying & running migration job (${MIGRATE_JOB})..."
gcloud run jobs deploy "$MIGRATE_JOB" \
  --region="$GCP_REGION" \
  --image="$API_IMAGE" \
  --service-account="$RUNTIME_SA_EMAIL" \
  --set-cloudsql-instances="$CONNECTION_NAME" \
  --set-secrets="DATABASE_URL=${DB_SECRET_NAME}:latest" \
  --memory=1Gi \
  --cpu=1 \
  --task-timeout=300s \
  --max-retries=0 \
  --command=/app/entrypoint.sh \
  --args="^~^sh~-c~alembic upgrade head && (guna ingest --source official --data-dir /data || true) && guna db load --data-dir /data && guna db verify"

gcloud run jobs execute "$MIGRATE_JOB" --region="$GCP_REGION" --wait

API_ENV_VARS="GUNA_API_TITLE=${GUNA_API_TITLE}@GUNA_API_CORS_ORIGINS=${GUNA_API_CORS_ORIGINS}@GUNA_API_REFRESH_COOKIE_SECURE=${GUNA_API_REFRESH_COOKIE_SECURE}@GUNA_API_REFRESH_COOKIE_SAMESITE=${GUNA_API_REFRESH_COOKIE_SAMESITE}"
for VAR_NAME in \
  GUNA_API_KAKAO_CLIENT_ID \
  GUNA_API_KAKAO_CLIENT_SECRET \
  GUNA_API_KAKAO_REDIRECT_URI \
  GUNA_API_GOOGLE_CLIENT_ID \
  GUNA_API_GOOGLE_CLIENT_SECRET \
  GUNA_API_GOOGLE_REDIRECT_URI; do
  VAR_VAL="${!VAR_NAME:-}"
  if [ -n "$VAR_VAL" ]; then
    API_ENV_VARS="${API_ENV_VARS}@${VAR_NAME}=${VAR_VAL}"
  fi
done

echo "[deploy] 4/6 deploying API service (${API_SERVICE})..."
gcloud run deploy "$API_SERVICE" \
  --region="$GCP_REGION" \
  --image="$API_IMAGE" \
  --allow-unauthenticated \
  --service-account="$RUNTIME_SA_EMAIL" \
  --set-cloudsql-instances="$CONNECTION_NAME" \
  --set-secrets="DATABASE_URL=${DB_SECRET_NAME}:latest,GUNA_API_JWT_SECRET=${JWT_SECRET_NAME}:latest" \
  --set-env-vars="^@^${API_ENV_VARS}" \
  --port=8080 \
  --min-instances=0 \
  --max-instances=5 \
  --memory=1Gi \
  --cpu=1 \
  --timeout=120s

API_URL="$(gcloud run services describe "$API_SERVICE" --region="$GCP_REGION" --format="value(status.url)")"
echo "  -> API_URL=${API_URL}"

echo "[deploy] 5/6 deploying Web service (${WEB_SERVICE})..."
gcloud run deploy "$WEB_SERVICE" \
  --region="$GCP_REGION" \
  --image="$WEB_IMAGE" \
  --allow-unauthenticated \
  --set-env-vars="API_UPSTREAM_URL=${API_URL}" \
  --port=8080 \
  --min-instances=0 \
  --max-instances=5 \
  --memory=256Mi \
  --cpu=1 \
  --timeout=120s

echo "[deploy] 6/6 deploying weekly sync job (${SYNC_JOB}) & Cloud Scheduler (${SCHEDULER_JOB})..."
gcloud run jobs deploy "$SYNC_JOB" \
  --region="$GCP_REGION" \
  --image="$API_IMAGE" \
  --service-account="$RUNTIME_SA_EMAIL" \
  --set-cloudsql-instances="$CONNECTION_NAME" \
  --set-secrets="DATABASE_URL=${DB_SECRET_NAME}:latest" \
  --set-env-vars="API_BASE_URL=${API_URL}" \
  --memory=1Gi \
  --cpu=1 \
  --task-timeout=600s \
  --max-retries=1 \
  --command=/app/entrypoint.sh \
  --args="/app/scripts/weekly-sync.sh"

gcloud run jobs add-iam-policy-binding "$SYNC_JOB" \
  --region="$GCP_REGION" \
  --member="serviceAccount:${SCHEDULER_SA_EMAIL}" \
  --role="roles/run.invoker" >/dev/null

SCHEDULER_URI="https://${GCP_REGION}-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/${GCP_PROJECT_ID}/jobs/${SYNC_JOB}:run"
if gcloud scheduler jobs describe "$SCHEDULER_JOB" --location="$GCP_REGION" >/dev/null 2>&1; then
  gcloud scheduler jobs update http "$SCHEDULER_JOB" \
    --location="$GCP_REGION" \
    --schedule="5,30,55 21 * * 6" \
    --time-zone="Asia/Seoul" \
    --http-method=POST \
    --uri="$SCHEDULER_URI" \
    --oauth-service-account-email="$SCHEDULER_SA_EMAIL"
else
  gcloud scheduler jobs create http "$SCHEDULER_JOB" \
    --location="$GCP_REGION" \
    --schedule="5,30,55 21 * * 6" \
    --time-zone="Asia/Seoul" \
    --http-method=POST \
    --uri="$SCHEDULER_URI" \
    --oauth-service-account-email="$SCHEDULER_SA_EMAIL"
fi

WEB_URL="$(gcloud run services describe "$WEB_SERVICE" --region="$GCP_REGION" --format="value(status.url)")"
echo ""
echo "[deploy] verifying ${WEB_URL}/health/ready ..."
curl -sf "${WEB_URL}/health/ready"
echo ""
echo ""
echo "[deploy] SUCCESS"
echo "  Web URL : ${WEB_URL}"
echo "  API URL : ${API_URL}"
