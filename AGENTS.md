# 구나 — Project Briefing & Agent Rules (v2)

이 문서는 새 세션에서 자동으로 로드되는 **구나 v2 리빌드** 프로젝트 규칙·현재 상태 문서입니다.

## 1. 브랜드 및 핵심 원칙 (절대 규칙)

- **서비스명**: **`구나`** (순수 한글 단독 표기)
  - **사용자 화면 UI·타이틀·문구·버튼에 `(guna)` 영문 병기 금지**
- **모바일 퍼스트 & 입력 안정성**:
  - 모든 `<input>`, `<textarea>`, `<select>` 기본 폰트 크기 **`16px` 이상** 유지 (iOS Safari 자동 확대 방지)
  - `min-h-dvh`, `overflow-x: clip` 유지 (모바일 가로 스크롤·배율 흔들림 방지)
  - 밝은 라이트 모드 기본 + 다크 모드 전환, Pretendard Variable 단일 폰트
- **슬림 백엔드 원칙**:
  - `api/`는 경량 FastAPI만 유지 (`numpy`/`scipy` 등 무거운 과학 패키지는 API에 넣지 않고 필요 시 별도 배치/워커로 분리)
  - 로컬 개발(WSL2)과 추후 GCP 운영 환경의 **PostgreSQL 18** 버전 일치
- **천천히, 한 단계씩 검증**:
  - 매 단계마다 로컬 브라우저(`http://localhost:5173`)에서 직접 써보고 만족할 때만 다음 단계로 진행
  - `archive/v1` 태그에 이전 v1 코드가 보존되어 있음 (`git show archive/v1:경로`로 참고만 가능)

## 2. 현재 진행 상태

- **작업 브랜치**: `v2/rebuild` (`archive/v1` 태그 박제 완료)
- **단계별 현황**:
  - ✅ **Step 0**: `archive/v1` 태그 박제, `v2/rebuild` 브랜치 생성, 구 코드/데이터/PG 19 볼륨 완전 초기화 (`.env.gcp` 보존)
  - ✅ **Step 1**: WSL2 로컬 Docker 풀스택 환경 구축 — **PostgreSQL 18 (`postgres:18-alpine`)** + **슬림 FastAPI (Python 3.15 + `uv`)** + **React 19 / TypeScript 5.9 / Vite 8 / Tailwind v4 / Biome v2.6 / Vitest 4 (Node 26 LTS + `pnpm 10`)**, `/health/live`·`/health/ready`·OpenAPI 계약 동기화·CI 워크플로 정비
  - ✅ **Step 2**: 핵심 **4탭 다이어트 IA**(`홈` · `QR·가계부` · `커뮤니티` · `번호 뽑기`) & **한글 `구` 모노그램 아이콘(시안 B)** 확정
  - ✅ **Step 3**: 한글 `구` 벡터 아이콘(`web/public/icon.svg`, `manifest.webmanifest`), Alembic `0001_users_sessions`(`users`, `refresh_tokens`), 슬림 인증/회원가입 API(`/api/v1/auth/*`, `/api/v1/users/me` — Argon2id + Rotating HttpOnly Refresh Cookie + 실시간 닉네임 중복 검사 + 서버 설정 기반 소셜 버튼 노출), 4탭 모바일 셸 & `AuthSheet`/`ProfileSheet` (`16px` 고정, 비밀번호 보기 토글, 랜덤 닉네임 추천, 라이트/다크/시스템 전환) — 백엔드 `alembic check`/`ruff`/`ty`/`pytest` **7 passed (97.32%)**, 프론트엔드 `biome`/`tsc`/`vitest` **2 passed**/`vite build` (**`242ms`**)
  - ✅ **Step 4**: 공식 동행복권 데이터 수집 파이프라인(`guna-api sync-draws`, **1~1256회차** PostgreSQL 18 신규 적재 완료), Alembic `0002_draws_and_ledger`(`draws`, `ledger_entries`), 순수 파이썬 로또 코어(`lotto_core.py` — QR 검증/채점/세후 실수령/수령 기한/CSPRNG 슬림 번호 추천), 통합 가계부 API(`/api/v1/draws/*`, `/api/v1/tickets/*`, `/api/v1/picks/generate`, `/api/v1/ledger/*` — 지연 자동 채점·관심/구매 분리·중복 QR 방지·로컬→계정 동기화), `번호 뽑기`(`Dices` 아이콘 교체, `Sparkles` 완전 제거) **1탭 추천→가계부 저장** + `QR·가계부`(카메라/사진/붙여넣기 QR·직접 입력·OMR 1:1 마킹) + `홈` 실시간 카운트다운·최신 회차·가계부 요약 — 백엔드 `alembic check`/`ruff`/`ty`/`pytest` **11 passed (97.33%)**, 프론트엔드 `biome`/`tsc`/`vitest` **3 passed**/`vite build` (**`265ms`**)
  - 🔜 **Step 5 (다음 작업)**: **커뮤니티** 핵심 구현 (인기글·당첨 인증 피드·주간 예측 배틀)

## 3. 저장소 구조

```text
api/            # 슬림 FastAPI (Python 3.15, uv, SQLAlchemy 2 async, Alembic, psycopg 3, Argon2id, PyJWT)
  src/guna_api/ # config.py, db.py, models.py, security.py, deps.py, errors.py, lotto_core.py, lotto_ingest.py, schemas_{auth,lotto}.py, service_{auth,lotto}.py, main.py, cli.py, routers/{health,auth,users,draws,tickets,ledger}.py
  alembic/      # DB 마이그레이션 (현재 HEAD: 0002_draws_and_ledger)
  tests/        # pytest (브랜치 커버리지 >= 95%)
  openapi.json  # 자동 생성 OpenAPI 스키마
web/            # React 19 + TypeScript 5.9 + Vite 8 + Tailwind v4 + Biome v2.6 + Vitest 4
  public/       # icon.svg (한글 '구' 모노그램), manifest.webmanifest
  src/api/      # openapi-fetch 클라이언트 (Bearer 미들웨어) & schema.d.ts
  src/components/ # AuthSheet.tsx, ProfileSheet.tsx, LottoBall.tsx, OmrSheet.tsx
  src/features/   # HomeTab.tsx, LedgerTab.tsx, PickTab.tsx
  src/lib/      # theme.tsx, auth.tsx, format.ts, localLedger.ts
docker/         # PostgreSQL 18 초기화 스크립트 (guna_test 자동 생성)
compose.yaml    # WSL2 원커맨드 로컬 개발 환경 (db + api + web)
```

## 4. 필수 개발 규칙 & 로컬 검증 명령

```bash
# 1) 로컬 풀스택 기동 (WSL2)
docker compose up -d --build

# 2) 백엔드 검증 (Alembic + OpenAPI + ruff + ty + pytest)
docker compose exec -T api sh -c "uv run alembic upgrade head && uv run alembic check && uv run guna-api export-openapi && uv run ruff check . && uv run ruff format --check . && uv run ty check src tests && uv run pytest"

# 3) 프론트엔드 검증 (OpenAPI 타입 + Biome + tsc + Vitest + build)
docker compose exec -T web sh -c "pnpm gen:api && pnpm check && pnpm typecheck && pnpm test && pnpm build"
```

- API 스키마/라우터 변경 시 **반드시** `api/openapi.json`과 `web/src/api/schema.d.ts`를 함께 갱신합니다.
- DB 모델 변경 시 Alembic 마이그레이션 추가 후 `alembic upgrade head && alembic check`를 통과시킵니다.
- `api/src/`에서 표준 라이브러리 `random` 사용을 금지합니다(`ruff` `S311`).
- `.env`, `.env.gcp`, `.env.local`, `backups/` 등 시크릿 파일은 절대 커밋하지 않습니다.
- `git push`는 사용자가 직접 수행합니다.
