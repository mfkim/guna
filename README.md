# 구나 (guna)

> **“찍으면 기록되고, 당첨되면 배지가 되는 내 손안의 로또 가계부”**
> 한국 로또 6/45 데이터·통계·QR 당첨확인·추천·커뮤니티 서비스 (`by kmgu`)

*“이번 주 번호는 이거구나.” / “또 5등 됐구나.” / “올해 이만큼 썼구나.”*

- **처음 열거나 다른 PC에서 Antigravity를 켰다면?** → [`AGENTS.md`](./AGENTS.md)가 프로젝트 현재 상태·규칙·테스트 명령을 자동으로 안내합니다.
- **전체 기획 · 2027-01-01 런칭 일정** → [`docs/roadmap.md`](./docs/roadmap.md)
- **사업성 · 수익화 · 런칭 전략** → [`docs/business-plan.md`](./docs/business-plan.md)
- **GCP 배포 & `guna-518216` 연결 가이드** → [`docs/deploy-gcp.md`](./docs/deploy-gcp.md)

---

## 현재 개발 현황 (`main` + `feat/launch-2027-ready`)

| 단계 | 내용 | 상태 |
|---|---|---|
| **v1** | 데이터 수집·검증, PostgreSQL 19 + Alembic(`0003`), 통계/무작위성/백테스트, 안티크라우딩, 명당 분석, FastAPI + React v1 | ✅ 완료 |
| **Phase 1** | **구나(`guna`)** v2.1 기획 · 무로그인 우선 전략 · 모바일 5탭 IA · 당첨 배지/테두리 명세 | ✅ 완료 |
| **Phase 2** | GCP 서버리스 스택 (`Cloud Run` + `Cloud SQL` + `Jobs` + `Scheduler` + `Secret Manager` + WIF CD) | ✅ **라이브 배포 완료** (`guna-518216`) |
| **Phase 3A** | QR 파서·세후 실수령액, 타임머신 시뮬레이터, 럭키 스튜디오(사주/꿈/기분) + 독식 지수 크로스 진단 백엔드 | ✅ 완료 |
| **Phase 3B** | 회원/이메일(Argon2id)/카카오·구글 OAuth2, JWT/Refresh Rotation, 서버 가계부 동기화, 배지/테두리, 커뮤니티 CRUD 백엔드 (`0004`) | ✅ 완료 |
| **Phase 4** | 모바일 퍼스트 UI 리부트(라이트 기본 + 다크 전환), 하단 5탭 PWA, 카메라/사진 QR 스캐너, 수동 채점, 로컬→클라우드 가계부, GitHub Pro 자동화 | ✅ 완료 |
| **Phase 4.5** | `lotto` → **`guna`** 전면 리브랜딩, `guna` DB·공식 데이터 초기화, **Recharts v3** 업그레이드, CodeQL 올그린 & PR #10 `main` 머지, 사업성 전략서·2027-01-01 런칭 문서 정비 | ✅ 완료 |
| **Phase 5** | 럭키 스튜디오(양력/음력·오행 바·독식 게이지), 실전 OMR 1:1 마킹 뷰(Wake Lock), 타임머신 1080×1350 공유 카드(`guna.kr`), GPS 내 주변 1등 명당 레이더(카카오/네이버 길찾기), 신년 배너/`AdSlot`/PWA 설치 배너 (PR #11 머지) | ✅ 완료 |
| **Phase 6** | Alembic `0005`, 당첨 인증 피드 고도화(인라인 댓글·3종 작성기), 주간 예측 배틀 & 명예의 전당, 단톡방 로또 팟(`?pot=` 딥링크·세후 균등 분배·OMR 뷰) (PR #29 머지) | ✅ 완료 |
| **Phase 6.5** | 커뮤니티 중심 홈(실시간 인기글·당첨 인증·배틀/팟 카드), 인기순 정렬 API, 5번 탭 `커뮤니티` 승격, 공유 번호 `OMR 보기`/`번호 복사` (PR #30 머지) | ✅ 완료 |
| **Launch Freeze** | CodeQL #4 해소, 공식 1256회 `draws.csv` 최신화, `1200×630` OG 배너·SEO·`robots.txt`, 약관/개인정보/건전성 푸터 모달, PWA v2 & Nginx 보안 헤더 강화 | ✅ **오픈 준비 완료** |
| **2027-01-01** | PR #31 `main` 머지 → GCP 최종 재배포 → (선택) 커스텀 도메인·OAuth 키 연결 & 공식 오픈 | 🚀 **내일 오픈** |

---

## 기술 스택 (최신 구성)

| 영역 | 구성 |
|---|---|
| **Backend** | Python 3.15 (`uv`), FastAPI, SQLAlchemy 2 (async/sync), `psycopg` v3, Alembic, Argon2id, PyJWT, NumPy, SciPy, Pydantic v2 |
| **Database** | PostgreSQL 19 (로컬 개발) / Cloud SQL PostgreSQL 17 (GCP 운영) |
| **Frontend (`web/`)** | React 19, Vite 6, Tailwind CSS v4, Pretendard Variable, TanStack Query v5, `openapi-fetch`, **Recharts v3**, Leaflet, `jsQR`, `lucide-react`, PWA |
| **Quality** | `ruff`, `ty`, `pytest` (브랜치 커버리지 >=95%), Biome, TypeScript strict, Vitest, GitHub Pro (`CodeQL` + `Dependabot`) |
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
| **Recommendations** | `POST /api/v1/recommendations/generate`, `/lucky`, `GET .../lucky/presets` | 매출 보정 Ridge 안티크라우딩 & 사주/꿈/기분 추천 |
| **Predictions** | `GET/POST /api/v1/predictions` | 사전등록 예측 원장 조회·등록 |
| **Retailers** | `GET /api/v1/retailers/summary`, `/map`, `/{retailer_id}` | 전국 1·2등 명당 집계·지도 좌표·상세 이력 |
| **Auth** | `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout`, `/oauth/{provider}/*` | 이메일(Argon2id)·카카오/구글 OAuth2·JWT/Refresh Rotation |
| **Users** | `GET/PATCH /api/v1/users/me`, `GET /{user_id}/profile` | 내 프로필·연동 계정·공개 배지 미니 프로필 |
| **Ledger** | `GET /api/v1/ledger/summary`, `/tickets`, `POST /qr`, `/manual`, `/sync`, `PATCH/DELETE /{id}` | 서버 가계부·자동 채점·ROI/D-day·로컬→클라우드 일괄 동기화 |
| **Community** | `GET/POST /api/v1/community/posts`, `/{id}`, `POST /like`, `/comments` | 당첨 인증(QR 검증 필수)·번호 공유·자유글·댓글·좋아요 |
| **Battle** | `GET /api/v1/battle/current`, `/leaderboard`, `POST /entries` | 주간 예측 배틀(회차당 1조합)·자동 채점·포인트 명예의 전당 |
| **Pots** | `POST /api/v1/pots`, `GET /mine`, `/{invite_code}`, `POST /{invite_code}/entries` | 단톡방 로또 팟(무로그인 참여)·초대 코드·세후 균등 분배 |

---

## 내 화면에서 직접 확인하기

### 방법 1 · 가장 빠르고 확실한 통합 미리보기 (`http://127.0.0.1:18080`)
Cloud Run 운영 환경과 **똑같은 Docker 이미지**로 DB + API + Web을 한 번에 띄웁니다. (다른 프로젝트의 `8080` 포트와 충돌하지 않도록 기본 포트는 `18080`이며, `GUNA_LOCAL_PORT`로 변경 가능)

```bash
docker compose -f compose.local.yaml up -d --build
```
- PC 브라우저: `http://127.0.0.1:18080`
- 개발자 도구(`F12` → `Ctrl+Shift+M`)에서 **iPhone / Galaxy 모바일 크기**로 보시면 하단 5탭 PWA 화면을 바로 확인할 수 있습니다.

### 방법 2 · 개발 서버 핫리로드 (`API :18000` + `Web :5173`)
```bash
# 1) DB & 개발 컨테이너 기동
docker compose up -d

# 2) API 서버 실행 (터미널 1)
docker compose exec app uv run guna api serve --host 0.0.0.0 --port 18000

# 3) 프론트엔드 개발 서버 실행 (터미널 2)
docker run --rm -it -p 5173:5173 -v "$PWD":/work -w /work/web node:22-alpine sh -c "corepack enable && corepack prepare pnpm@10 --activate && pnpm dev"
```
- PC 브라우저: `http://localhost:5173`
- 같은 Wi-Fi의 스마트폰: `http://<PC-IP주소>:5173` (단, 카메라 QR 권한은 보안 정책상 HTTPS 또는 `localhost`에서만 활성화되며, 일반 HTTP에서는 **사진에서 QR 불러오기 / 빠른 체험 버튼**으로 확인 가능)

---

## 검증 & 주요 CLI 명령

```bash
# 백엔드 전체 검증 (Alembic + OpenAPI + ruff + ty + pytest)
docker compose exec -T app sh -c "uv run alembic upgrade head && uv run alembic check && uv run guna api export-openapi && uv run ruff check . && uv run ruff format --check . && uv run ty check src tests && uv run pytest"

# 프론트엔드 전체 검증 (frozen lockfile + OpenAPI 타입 + Biome + tsc + Vitest + build)
docker run --rm -v "$PWD":/work -w /work/web node:22-alpine sh -c "corepack enable && corepack prepare pnpm@10 --activate && pnpm install --frozen-lockfile && pnpm gen:api && pnpm check && pnpm typecheck && pnpm test && pnpm build"
```

```bash
# 데이터 수집·검증·DB 적재 (docker compose exec app uv run guna ...)
guna ingest --source official    # 공식 API 수집(실패 시 폴백) 및 CSV 저장
guna verify                      # draws.csv 무결성 검증
guna db load && guna db verify   # PostgreSQL 멱등 적재 및 검증
guna prizes sync                 # 회차별 매출액·1~5등 당첨금 동기화
guna retailers sync --recent 52  # 최근 52주 1·2등 명당 판매점 동기화
guna analyze --source db         # 피처 요약 및 무작위성 검정
guna backtest --source db        # 워크포워드 전략 vs 무작위 순열검정
```

---

## 문서 지도

- [`AGENTS.md`](./AGENTS.md) — Antigravity 자동 온보딩, 현재 상태, 코딩·검증 규칙
- [`docs/roadmap.md`](./docs/roadmap.md) — 구나 v2.1 마스터 로드맵, IA, 배지 명세, 2027-01-01 D-8 일정
- [`docs/business-plan.md`](./docs/business-plan.md) — 사업성·수익화 모델·규제 준수·2027 신년 런칭 전략
- [`docs/deploy-gcp.md`](./docs/deploy-gcp.md) — GCP(`guna-518216`) 설치·배포·운영 가이드
