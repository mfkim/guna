# 구나 (guna) GCP 서버리스 배포 & 운영 가이드

토요일 저녁 트래픽 피크 대응, 상시 HTTPS(소셜 로그인·QR 카메라·GPS 필수), 무중단 운영을 위해 **Google Cloud Platform (서울 리전 `asia-northeast3`)** 서버리스 스택을 사용합니다.

---

## 1. 아키텍처 개요

```text
외부 사용자 (HTTPS, 자동 인증서 / *.run.app 또는 커스텀 도메인)
   │
   ▼
Cloud Run: guna-web (Nginx + React SPA)
   ├── /            -> React 정적 자산 (gzip + 장기 캐시)
   └── /api, /health -> Cloud Run: guna-api (FastAPI + Uvicorn)
                            │  (Unix Socket via Cloud SQL Auth Proxy)
                            ▼
                      Cloud SQL for PostgreSQL 17 (guna-pg)
                        ▲
                        │  자동 백업 (매일 04:00 KST, 7일 보관)
Cloud Scheduler ────────┴──► Cloud Run Job: guna-weekly-sync
(매주 토요일 21:05 / 21:30 / 21:55 KST)  └── 수집 → 적재 → 검증 → 당첨금/명당 → 스냅샷 갱신
```

> **라이브 운영 URL (`guna-518216`, `asia-northeast3`)**
> - **Web**: `https://guna-web-khwzyfaalq-du.a.run.app`
> - **API**: `https://guna-api-khwzyfaalq-du.a.run.app`
> - **Cloud SQL**: `guna-518216:asia-northeast3:guna-pg` (`POSTGRES_17`)

| GCP 리소스 | 이름(기본값) | 역할 |
|---|---|---|
| Artifact Registry | `guna` | Docker 이미지 저장소 (`guna-api`, `guna-web`) |
| Cloud SQL | `guna-pg` (`db-f1-micro`, Postgres 17) | 관리형 DB + 매일 자동 백업 (`19:00 UTC` = `04:00 KST`) |
| Secret Manager | `guna-database-url`, `guna-jwt-secret` | DB 접속 URL(`DATABASE_URL`) 및 JWT 서명 키 자동 생성·암호화 저장 |
| Cloud Run Service | `guna-api` | FastAPI 백엔드 (`min=0, max=5`, `1Gi`, `1 vCPU`) |
| Cloud Run Service | `guna-web` | Nginx 프론트 + `/api` 프록시 (`min=0, max=5`, `256Mi`, `1 vCPU`) |
| Cloud Run Job | `guna-migrate` | 배포 시 `alembic upgrade head` + 공식 최신 회차 자동 수집 시도 + 적재/검증 |
| Cloud Run Job | `guna-weekly-sync` | 주간 데이터 수집·적재·검증·스냅샷 갱신 |
| Cloud Scheduler | `guna-weekly-sync-trigger` | 매주 토요일 `21:05`, `21:30`, `21:55` KST 배치 실행 |
| IAM Service Account | `guna-runtime`, `guna-scheduler` | 최소 권한 분리 |

> **장점**: 로컬 Mac에 Docker가 없어도 `deploy.sh`가 **Cloud Build**로 이미지를 원격 빌드하므로 `gcloud` CLI만으로 배포할 수 있습니다.

---

## 2. 사전 준비

1. GCP 콘솔에서 프로젝트 생성(현재 프로젝트: `guna-518216`) 및 **결제 계정/크레딧 연결**
2. 로컬에 Google Cloud CLI 설치 및 로그인:
   ```bash
   # macOS (Homebrew)
   brew install --cask gcloud-cli

   gcloud auth login
   gcloud config set project guna-518216
   ```
3. 환경 설정 파일 복사 및 수정:
   ```bash
   cp deploy/gcp/env.example .env.gcp
   ```
   `.env.gcp` 안의 `GCP_PROJECT_ID=your-gcp-project-id`를 `guna-518216`으로 변경합니다.

> **주의**: `.env.gcp`는 `.gitignore`에 포함되어 있어 Git에 커밋되지 않습니다.

---

## 3. Step 1 · 최초 1회 인프라 생성 (`bootstrap.sh`)

API 활성화, Artifact Registry, Cloud SQL 인스턴스/DB, Secret Manager DB 접속 문자열, 서비스 계정 및 IAM 권한을 한 번에(멱등하게) 생성합니다.

```bash
./deploy/gcp/bootstrap.sh
```

> Cloud SQL 인스턴스 최초 생성에는 약 5~10분 정도 소요됩니다. 이미 생성된 리소스나 시크릿은 덮어쓰지 않고 건너뜁니다.

---

## 4. Step 2 · 빌드 · 마이그레이션 · 배포 (`deploy.sh`)

```bash
./deploy/gcp/deploy.sh
```

자동으로 아래 순서를 수행하고 마지막에 라이브 HTTPS URL(`https://guna-web-xxxx.a.run.app`)과 `/health/ready` 응답을 출력합니다.

1. `guna-api` 이미지 원격 빌드 & 푸시 (Cloud Build)
2. `guna-web` 이미지 원격 빌드 & 푸시 (Cloud Build)
3. `guna-migrate` Cloud Run Job 실행 및 완료 대기 (`alembic upgrade head`, 공식 최신 회차 자동 수집 시도, 적재/검증)
4. `guna-api` Cloud Run 서비스 배포
5. `guna-web` Cloud Run 서비스 배포 (`API_UPSTREAM_URL` 자동 연결)
6. `guna-weekly-sync` Cloud Run Job + `guna-weekly-sync-trigger` Cloud Scheduler 설정

---

## 5. Step 3 · 최신 회차 즉시 반영 · 당첨금 · 명당 판매점 동기화

매주 토요일 밤 `guna-weekly-sync-trigger`가 자동으로 `guna-weekly-sync`를 3회(`21:05`, `21:30`, `21:55` KST) 실행합니다. **지금 즉시 최신 회차를 반영하거나 최초 1회 당첨금·명당 전체를 채우려면** 아래 명령을 실행하세요.

```bash
# 0) 지금 즉시 최신 공식 회차 수집 + DB 반영 + 스냅샷 갱신
gcloud run jobs execute guna-weekly-sync --region=asia-northeast3 --wait

# 1) 전체 회차 당첨금/매출액 동기화
gcloud run jobs execute guna-migrate \
  --region=asia-northeast3 \
  --args="guna,prizes,sync" \
  --wait

# 2) 전국 명당 판매점 동기화 (최근 52주 권장; 전체 회차는 수 분 소요 가능)
gcloud run jobs execute guna-migrate \
  --region=asia-northeast3 \
  --args="guna,retailers,sync,--recent,52" \
  --wait

# 3) 스냅샷 캐시 갱신 (WEB_URL은 배포 완료 시 출력된 주소)
curl -X POST "https://guna-web-khwzyfaalq-du.a.run.app/api/v1/analytics/snapshots/refresh"
```

---

## 6. Step 4 · 추후 커스텀 도메인 & GitHub Actions 자동 배포

### 커스텀 도메인 연결 (도메인 구매 후)
1. **Cloud Run → `guna-web` → 도메인 관리 → 매핑 추가**에서 도메인(예: `guna.kr`) 연결
2. 안내되는 DNS 레코드(A/AAAA/CNAME)를 도메인 등록기관(또는 Cloudflare)에 추가하면 Google 관리형 HTTPS 인증서가 자동 발급됩니다.
3. `.env.gcp`의 `GUNA_API_CORS_ORIGINS`에 실제 도메인(`["https://guna.kr"]`)을 추가한 뒤 `./deploy/gcp/deploy.sh`를 다시 실행합니다.

### GitHub Actions 자동 배포 (WIF)
[`.github/workflows/deploy-gcp.yml`](../.github/workflows/deploy-gcp.yml) 워크플로가 준비되어 있습니다.
GitHub 저장소 **Settings → Secrets and variables → Actions → Variables**에 아래 3가지를 등록하면 `main` 브랜치 푸시 시 자동 배포됩니다. (미등록 상태에서는 자동으로 스킵됩니다.)

- `GCP_PROJECT_ID`
- `GCP_WORKLOAD_IDENTITY_PROVIDER`
- `GCP_DEPLOY_SERVICE_ACCOUNT`

---

## 7. 비용 관리 & 운영 치트시트

- **예상 비용**: Cloud SQL `db-f1-micro` 상시 구동 기준 소규모 서비스 월 약 \$15~\$35 구간 (GCP 신규 크레딧 사용 가능). Cloud Run은 요청이 없을 때 `min-instances=0`으로 비용이 거의 발생하지 않습니다.
- **예산 알림 권장**: GCP 콘솔 **결제 → 예산 및 알림**에서 월 \$20 / \$50 알림을 설정해 두세요.

### 자주 쓰는 명령어

```bash
# API 실시간 로그 보기
gcloud run services logs tail guna-api --region=asia-northeast3

# Web 실시간 로그 보기
gcloud run services logs tail guna-web --region=asia-northeast3

# 주간 수집 배치 수동 실행
gcloud run jobs execute guna-weekly-sync --region=asia-northeast3 --wait

# 로컬에서 Cloud Run 동일 이미지로 전체 스택 미리보기 (기본 포트 18080, GUNA_LOCAL_PORT로 변경 가능)
docker compose -f compose.local.yaml up -d --build
```
