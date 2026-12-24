# 구나 (guna)

> **“찍으면 기록되고, 당첨되면 배지가 되는 내 손안의 로또 가계부”**
> 한국 로또 6/45 데이터·통계·QR 당첨확인·추천·커뮤니티 서비스 (`by kmgu`)

*“이번 주 번호는 이거구나.” / “또 5등 됐구나.” / “올해 이만큼 썼구나.”*

- **처음 열거나 다른 PC에서 Antigravity를 켰다면?** → [`AGENTS.md`](./AGENTS.md)가 프로젝트 현재 상태·규칙·테스트 명령을 자동으로 안내합니다.
- **전체 기획과 단계별 진행 현황** → [`docs/roadmap.md`](./docs/roadmap.md)
- **GCP 배포 & `guna-518216` 연결 가이드** → [`docs/deploy-gcp.md`](./docs/deploy-gcp.md)

---

## 현재 진행 현황 (`feat/v2-overhaul`)

| 단계 | 내용 | 상태 |
|---|---|---|
| **v1** | 데이터 수집·검증, PostgreSQL 19 + Alembic(`0003`), 통계/무작위성/백테스트, 안티크라우딩, 명당 분석, FastAPI + React v1 | ✅ 완료 |
| **Phase 1** | **구나(`guna`)** v2.1 기획 · 무로그인 우선 전략 · 모바일 5탭 IA · 당첨 배지/테두리 명세 | ✅ 완료 |
| **Phase 2** | GCP 서버리스 스택 (`Cloud Run` + `Cloud SQL` + `Jobs` + `Scheduler` + `Secret Manager` + WIF CD) | ✅ 코드 완료 *(배포 대기)* |
| **Phase 3A** | QR 파서·세후 실수령액, 타임머신 시뮬레이터, 럭키 스튜디오(사주/꿈/기분) + 독식 지수 크로스 진단 백엔드 | ✅ 완료 *(160 tests, 99.81%)* |
| **Phase 3B** | 회원/이메일(Argon2)/카카오·구글 소셜 로그인, 서버 가계부 동기화, 자동 인증 배지·테두리, 커뮤니티 백엔드 | 🔜 다음 작업 |
| **Phase 4** | 모바일 퍼스트 UI 리부트 (라이트/다크), 카메라 QR 스캐너, 로또 가계부 MVP | ⏳ 예정 |
| **Phase 5** | 추천 2-트랙 UI, OMR 1:1 마킹 뷰, 타임머신 공유 카드, GPS 명당 레이더 | ⏳ 예정 |
| **Phase 6** | 당첨 인증 피드, 주간 예측 배틀, 단톡방 로또 팟, `main` 머지 & GCP 라이브 오픈 | ⏳ 예정 |

---

## 기술 스택

| 영역 | 구성 |
|---|---|
| **Backend** | Python 3.15 (`uv`), FastAPI, SQLAlchemy 2 (async/sync), `psycopg` v3, Alembic, NumPy, SciPy, Pydantic v2 |
| **Database** | PostgreSQL 19 (로컬 개발) / Cloud SQL PostgreSQL 17 (GCP 운영) |
| **Frontend (`web/`)** | React 19, Vite, Tailwind CSS v4, TanStack Query, `openapi-fetch`, Recharts, Leaflet, `lucide-react` |
| **Quality** | `ruff`, `ty`, `pytest` (브랜치 커버리지 >=95%), Biome, TypeScript strict, Vitest |
| **Infra (GCP)** | Cloud Run (`guna-web`, `guna-api`), Cloud Run Jobs, Cloud Scheduler, Secret Manager, Artifact Registry, Cloud Build, GitHub Actions WIF |

---

## 구현된 주요 API (OpenAPI 3.1)

| 그룹 | 엔드포인트 | 설명 |
|---|---|---|
| **Health** | `GET /health/live`, `GET /health/ready` | 프로세스·DB 준비 상태 확인 |
| **Draws** | `GET /api/v1/draws`, `/latest`, `/{round_no}` | 역대 회차·당첨금·매출액 조회 |
| **Tickets** | `POST /api/v1/tickets/scan-qr`, `/check` | 동행복권 QR 파싱·세후 실수령액·지급기한·수동 채점 |
| **Analytics** | `GET /api/v1/analytics/overview`, `/backtest` | 무작위성 검정 6종, 워크포워드 백테스트 (스냅샷 캐시) |
| **Analytics** | `POST /api/v1/analytics/timemachine`, `/snapshots/refresh` | 1회~최신회 타임머신 시뮬레이터 & 독식 지수 진단 |
| **Recommendations** | `POST /api/v1/recommendations/generate` | 매출 보정 Ridge 안티크라우딩 조합 생성 |
| **Recommendations** | `POST /api/v1/recommendations/lucky`, `GET .../presets` | 사주 오행 · 꿈 해몽(12종) · 기분(8종) 추천 + 독식 진단 |
| **Predictions** | `GET/POST /api/v1/predictions` | 사전등록 예측 원장 조회·등록 |
| **Retailers** | `GET /api/v1/retailers/summary`, `/map`, `/{retailer_id}` | 전국 1·2등 명당 집계·지도 좌표·상세 이력 |

---

## 빠른 시작 & 검증 (Docker 기반)

```bash
# 1) 개발 컨테이너 기동 (Python 3.15 + uv + PostgreSQL 19)
docker compose up -d

# 2) 백엔드 CI 전체 (OpenAPI 내보내기 + lint + format + typecheck + pytest)
docker compose exec -T app sh -c "uv run lotto api export-openapi && uv run ruff check . && uv run ruff format --check . && uv run ty check src tests && uv run pytest"

# 3) 프론트엔드 계약 동기화 및 검증
docker run --rm -v "$PWD":/work -w /work/web node:22-alpine sh -c "corepack enable && corepack prepare pnpm@10 --activate && pnpm install --frozen-lockfile && pnpm gen:api && pnpm check && pnpm typecheck && pnpm test"

# 4) 로컬에서 Cloud Run 동일 이미지 미리보기 (http://127.0.0.1:8080)
docker compose -f compose.local.yaml up -d --build
```

### 주요 CLI 명령 (`docker compose exec app uv run lotto ...`)

```bash
lotto ingest                     # 공식 API -> 실패 시 미러 폴백, 검증 후 CSV 저장
lotto verify                     # draws.csv 무결성 검증
lotto db load && lotto db verify # PostgreSQL 멱등 적재 및 검증
lotto prizes sync                # 회차별 매출액·1~5등 당첨금 동기화
lotto retailers sync             # 전국 1·2등 명당 판매점 동기화
lotto analyze --source db        # 피처 요약 및 무작위성 검정
lotto backtest --source db       # 워크포워드 전략 vs 무작위 순열검정
lotto recommend                  # 안티크라우딩 조합 생성
lotto score predictions/1254.json # 사전등록 예측 로그 채점
```

---

## 데이터 무결성 & 예측 로그 규칙

- 회차는 1부터 빠짐·중복 없이 이어지고, 번호 6개는 1~45 오름차순·중복 없음, 보너스는 본번호와 겹치지 않아야 합니다.
- 추첨일은 토요일(`2002-12-07 + 7일 × (회차-1)`)이며 미래 날짜와 과거 회차 변조를 거부합니다.
- `data/raw/baseline_mirror_1-1253.json`은 최초 기준 스냅샷으로 변경하지 않습니다.
- `predictions/<회차>.json`은 추첨 전에 커밋·푸시하고 추첨 후 수정하지 않습니다(사전 등록).
- 데이터 소스: 공식 `dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all` → 폴백 미러 `jinhom6225/lotto-results`.

---

## 문서 지도

- [`AGENTS.md`](./AGENTS.md) — Antigravity 자동 온보딩, 현재 상태, 코딩·검증 규칙
- [`docs/roadmap.md`](./docs/roadmap.md) — 구나 v2.1 마스터 로드맵, IA, 당첨 인증 배지/테두리 명세
- [`docs/deploy-gcp.md`](./docs/deploy-gcp.md) — GCP(`guna-518216`) 설치·배포·운영 가이드
