# 구나

> *찍으면 기록되고, 당첨되면 배지가 되는 **구나*** — v2 클린 리빌드

이전 v1 코드는 `archive/v1` 태그에 보관되어 있으며, `v2/rebuild` 브랜치에서 로컬(WSL2 + Docker) 환경부터 완전히 새롭게 구축하고 있습니다.

---

## 기술 스택 (2027.01 최신 안정 / LTS)

| 영역 | 구성 |
|---|---|
| **Backend (`api/`)** | Python 3.15 (`uv`), 슬림 FastAPI, SQLAlchemy 2 (async), Alembic, `psycopg` v3, Pydantic v2 |
| **Database** | PostgreSQL 18 (`postgres:18-alpine`) — Cloud SQL GA 기본 버전과 동일 |
| **Frontend (`web/`)** | Node.js 26 LTS (`pnpm 10`), React 19, TypeScript 5.9, Vite 8 (Rolldown), Tailwind CSS v4, Pretendard Variable, TanStack Query v5, `openapi-fetch` |
| **Quality** | `ruff`, `ty`, `pytest` (브랜치 커버리지 >=95%), Biome v2.6, Vitest 4, GitHub Actions + CodeQL v4 + Dependabot |

---

## 로컬(WSL2) 실행 방법

```bash
# 1) DB(PostgreSQL 18) + API(FastAPI) + Web(Vite 8) 원커맨드 실행
docker compose up -d --build

# 2) 상태 확인
docker compose ps
```

- **웹 화면**: http://localhost:5173
- **API 문서(Swagger)**: http://localhost:18000/docs
- **헬스체크**: http://localhost:18000/health/ready *(프록시 경유: http://localhost:5173/health/ready)*
- **PostgreSQL 18**: `127.0.0.1:15432` (`guna` / `guna_test`, 계정 `guna` / 비밀번호 `guna_dev`)

### 테스트 & 품질 게이트

```bash
# 백엔드
docker compose exec -T api sh -c "uv run alembic upgrade head && uv run alembic check && uv run guna-api export-openapi && uv run ruff check . && uv run ruff format --check . && uv run ty check src tests && uv run pytest"

# 프론트엔드
docker compose exec -T web sh -c "pnpm gen:api && pnpm check && pnpm typecheck && pnpm test && pnpm build"
```

---

## 진행 단계

- [x] **Step 0**: `archive/v1` 태그 박제 및 `v2/rebuild` 완전 초기화
- [x] **Step 1**: WSL2 로컬 Docker 환경 구축 (`PostgreSQL 18` + `Python 3.15 슬림 FastAPI` + `Node 26 LTS / React 19 / Vite 8 / Biome v2.6`)
- [x] **Step 2**: 핵심 **4탭 다이어트 IA**(`홈` · `QR·가계부` · `커뮤니티` · `번호 뽑기`) & **한글 `구` 모노그램 아이콘(시안 B)** 확정
- [x] **Step 3**: 한글 `구` 벡터 아이콘, 슬림 회원가입/로그인 API(`0001_users_sessions`, Argon2id, HttpOnly Refresh 회전, 실시간 닉네임 확인), 4탭 모바일 셸 & `AuthSheet`/`ProfileSheet`
- [x] **Step 4**: 공식 로또 데이터 신규 적재(`1~1256회차`), **`번호 뽑기` → 1탭 가계부 저장**(`Dices` 아이콘 교체), **QR·가계부**(카메라/사진/붙여넣기 QR·직접 입력·OMR 1:1 마킹·비로그인 로컬→계정 동기화), `홈` 카운트다운·최신 당첨번호·가계부 요약
- [ ] **Step 5**: **커뮤니티** (인기글·당첨 인증 피드·주간 예측 배틀)
- [ ] **최종**: GCP 운영 환경 이관 및 배포
