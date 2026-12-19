# 구나 (guna) 우분투 홈서버 Docker 운영 가이드

남는 노트북(Ubuntu Server + Docker 설치 완료 상태)에 **구나 (`guna`)** 운영 스택을 띄우고, 외부 사용자에게 HTTPS로 안전하게 서비스하기 위한 런북입니다.

---

## 1. 운영 아키텍처

모든 서비스는 내부 브리지 네트워크(`guna_net`) 안에서만 통신하며, DB(`5432`)와 API(`8000`) 포트는 외부에 직접 노출하지 않습니다.

```text
외부 사용자 (HTTPS)
   │
   ▼
Cloudflare Tunnel (cloudflared, --profile tunnel)
   │  http://web:80
   ▼
Nginx (web, 127.0.0.1:8080)
   ├── /          -> React SPA 정적 파일
   └── /api, /health -> FastAPI (api:8000)
                           │
                           ▼
                     PostgreSQL 19 (db:5432)
                       ▲          ▲
           주간 수집 ──┘          └── 매일 04:00 KST 백업
      (scheduler, 토 21:05/21:30)   (backup -> ./backups/*.sql.gz)
```

| 서비스 | 역할 | 비고 |
|---|---|---|
| `db` | PostgreSQL 19 | 노트북 메모리 맞춤 튜닝(`shared_buffers=256MB`), 외부 포트 미개방 |
| `migrate` | Alembic + 초기 적재 | 기동 시 `alembic upgrade head` 및 `draws.csv` 자동 적재/검증 후 종료 |
| `api` | FastAPI + Uvicorn | 비루트(`guna`) 실행, `/health/live` 헬스체크 |
| `web` | Nginx + React 빌드 | Gzip, 정적 자산 장기 캐시, `/api` 프록시 |
| `scheduler` | 주간 자동 수집기 | 매주 토요일 `21:05`, `21:30` KST 자동 수집·스냅샷 갱신 |
| `backup` | DB 자동 백업 | 기동 시 1회 + 매일 `04:00` KST `pg_dump` 압축 백업 (`14일` 보관) |
| `cloudflared` | 외부 HTTPS 터널 | `--profile tunnel` 지정 시 활성화 (공유기 포트포워딩 불필요) |

---

## 2. 우분투 서버 최초 설치 및 기동

### 2-1. 저장소 클론 및 브랜치 체크아웃

```bash
git clone https://github.com/mfkim/guna.git
cd guna
git checkout feat/v2-overhaul
```

### 2-2. 운영 환경 변수 파일 생성 (`.env.prod`)

```bash
cp .env.prod.example .env.prod
```

강력한 DB 비밀번호를 생성해 `.env.prod`의 `POSTGRES_PASSWORD`에 넣어주세요.

```bash
openssl rand -hex 24
```

`.env.prod` 편집 예시:

```ini
POSTGRES_USER=guna
POSTGRES_PASSWORD=여기에_방금_생성한_랜덤값
POSTGRES_DB=guna
GUNA_HTTP_PORT=8080
LOTTO_API_CORS_ORIGINS=["http://localhost:8080"]
BACKUP_RETENTION_DAYS=14
```

> **주의**: `.env.prod`와 `./backups/`는 `.gitignore`에 포함되어 있어 Git에 커밋되지 않습니다.

### 2-3. 빌드 및 첫 기동

```bash
docker compose --env-file .env.prod -f compose.prod.yaml up -d --build
```

기동 상태 및 헬스체크 확인:

```bash
docker compose --env-file .env.prod -f compose.prod.yaml ps
curl -s http://127.0.0.1:8080/health/ready
```

`{"status":"ok","database":"connected","latest_round":...}` 응답이 나오면 DB, 마이그레이션, API, Nginx가 모두 정상 연결된 것입니다.

---

## 3. 최초 1회 전체 당첨금 · 명당 판매점 데이터 동기화

`migrate` 컨테이너는 `draws.csv` 기본 회차를 먼저 적재합니다. 1등 당첨금·판매액 및 전국 1·2등 명당 판매점 이력까지 채우려면 최초 1회 아래 명령을 실행하세요.

```bash
# 1) 회차별 매출액 / 1~5등 당첨금·당첨자 수 동기화
docker compose --env-file .env.prod -f compose.prod.yaml exec api lotto prizes sync

# 2) 전국 명당 판매점 이력 동기화 (전체 회차는 수 분 소요될 수 있음)
docker compose --env-file .env.prod -f compose.prod.yaml exec api lotto retailers sync

# 3) 통계/백테스트 스냅샷 캐시 생성
curl -X POST http://127.0.0.1:8080/api/v1/analytics/snapshots/refresh
```

---

## 4. 도메인 연결 및 외부 공개 (Cloudflare Tunnel)

공유기 포트포워딩 없이 무료 HTTPS, 소셜 로그인 OAuth 콜백, 모바일 카메라 QR 스캔, GPS 명당 지도를 모두 지원하기 위해 **Cloudflare Tunnel**을 사용합니다.

1. 도메인(예: `guna.kr` 또는 보유 도메인)의 네임서버를 Cloudflare로 연결합니다.
2. Cloudflare Zero Trust 대시보드 → **Networks → Tunnels → Create a tunnel** (`Cloudflared`)에서 터널을 생성합니다.
3. 발급된 토큰을 `.env.prod`의 `CLOUDFLARE_TUNNEL_TOKEN=...`에 입력하고 `LOTTO_API_CORS_ORIGINS`에 실제 도메인(`["https://guna.kr"]`)을 추가합니다.
4. Cloudflare 터널 **Public Hostname** 설정에서 서비스 URL을 아래와 같이 지정합니다.
   - Domain: `guna.kr` (또는 `app.guna.kr`)
   - Service Type: `HTTP`
   - URL: `web:80`
5. 터널 프로필을 포함해 재기동합니다.

```bash
docker compose --env-file .env.prod -f compose.prod.yaml --profile tunnel up -d
```

---

## 5. 운영 치트시트

### 로그 확인

```bash
docker compose --env-file .env.prod -f compose.prod.yaml logs -f api scheduler backup
```

### 주간 수집 수동 실행

```bash
docker compose --env-file .env.prod -f compose.prod.yaml exec scheduler /app/scripts/weekly-sync.sh
```

### 코드 업데이트 반영 (새 커밋 배포)

```bash
git pull origin feat/v2-overhaul
docker compose --env-file .env.prod -f compose.prod.yaml up -d --build
```

(이미 `--profile tunnel`을 사용 중이라면 뒤에 `--profile tunnel`을 붙여주세요.)

### 백업 파일로 DB 복구

```bash
# api/scheduler/web 중지 후 복구 권장
docker compose --env-file .env.prod -f compose.prod.yaml stop api scheduler web
gunzip -c backups/guna_YYYYMMDD_HHMMSS.sql.gz | \
  docker compose --env-file .env.prod -f compose.prod.yaml exec -T db \
  psql -U guna -d guna
docker compose --env-file .env.prod -f compose.prod.yaml start api scheduler web
```

### 방화벽(UFW) 권장 설정

Cloudflare Tunnel을 쓰면 외부에서 노트북으로 직접 들어오는 HTTP/HTTPS 포트를 열 필요가 없습니다. 공유기 포트포워딩도 모두 닫아두고, 로컬 네트워크 SSH(`22`)만 허용해 두면 가장 안전합니다.
