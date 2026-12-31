# 구나 (guna) — Project Briefing & Agent Rules

이 파일은 다른 PC나 새 세션에서 Antigravity를 열었을 때 자동으로 로드되는 프로젝트 온보딩·규칙 문서입니다.

## 1. 브랜드 및 서비스 정체성

- **서비스명**: **구나 (`guna`)** by `kmgu`
  - 슬로건: *"찍으면 기록되고, 당첨되면 배지가 되는 내 손안의 로또 가계부"*
  - 카피 톤: *"이번 주 번호는 이거구나."* / *"또 5등 됐구나."* / *"올해 이만큼 썼구나."*
- **핵심 전략 (v2.1)**:
  - **모바일 퍼스트** (토스/핀테크 스타일 밝은 라이트 모드 기본 + 다크 모드 전환)
  - **무로그인 유틸리티 우선**: 방문 즉시 QR 당첨확인·로컬 가계부·타임머신·독식 지수·주변 명당·럭키 스튜디오(사주/꿈/기분) 사용 가능
  - **가치가 생기는 순간 소셜 로그인 유도**: 기기 간 백업, 당첨 인증 배지/테두리 적립, 주간 배틀/커뮤니티 참여 시 카카오·구글 1초 로그인
- **상세 기획 및 로드맵**: `docs/roadmap.md`
- **GCP 배포 가이드**: `docs/deploy-gcp.md`

## 2. 현재 진행 상태 (Living Status)

- **원격 저장소**: `https://github.com/mfkim/guna.git` (Python 패키지명: `src/guna`, CLI: `guna`, 환경변수: `GUNA_API_*`, DB: `guna`)
- **작업 브랜치**: `feat/launch-2027-ready` (`main`에 PR #30까지 머지 완료, Dependabot 묶음 설정 적용)
- **목표 오픈일**: **2027-01-01** (신년 런칭 → 1/2 토요일 첫 추첨 피크 연동)
- **GCP 프로젝트**: `guna-518216` (리전 `asia-northeast3`, 서울 — **첫 라이브 배포 완료!**)
  - Web: `https://guna-web-khwzyfaalq-du.a.run.app`
  - API: `https://guna-api-khwzyfaalq-du.a.run.app`
  - Cloud SQL: `guna-518216:asia-northeast3:guna-pg` (`POSTGRES_17`)
  - Cloud Scheduler: `guna-weekly-sync-trigger` (매주 토요일 `21:05, 21:30, 21:55` KST 자동 수집)
  - `/health/ready`: `latest_round: 1256` 확인
- **사업성/수익화 문서**: `docs/business-plan.md`
- **단계별 현황**:
  - ✅ **v1**: 데이터 파이프라인(`ingest`/`validate`), 통계/무작위성 검정(`stats`), 백테스트(`backtest`), 안티크라우딩 추천(`recommend`), 명당 분석(`retailers`), PostgreSQL 19 + Alembic (`0003`), FastAPI v1, React v1
  - ✅ **Phase 1**: v2.1 기획 · 모바일 IA · 당첨 인증 배지/테두리 설계 확정
  - ✅ **Phase 2**: GCP 서버리스 운영 스택 (`Cloud Run` + `Cloud SQL` + `Cloud Run Jobs` + `Cloud Scheduler` + `Secret Manager` + `Artifact Registry` + GitHub Actions WIF CD)
  - ✅ **Phase 3A**: 무로그인 백엔드 코어 엔진 (동행복권 QR 파서·세후 실수령액·지급기한, 타임머신 시뮬레이터, 럭키 스튜디오 사주/꿈/기분 + 독식 지수 크로스 진단) — `pytest` 160 passed, 99.81% branch coverage
  - ✅ **Phase 3B**: 회원·소셜 로그인·서버 가계부·배지·커뮤니티 백엔드 (Alembic `0004`, Argon2id + 카카오/구글 OAuth2 + JWT/HttpOnly Refresh Token Rotation, 로컬→서버 가계부 동기화, 자동 채점·ROI·KST D-day, QR 인증 배지/테두리/칭호, 커뮤니티 CRUD/댓글/좋아요) — `pytest` 170 passed, 97.87% branch coverage
  - ✅ **Phase 4**: 구나 모바일 퍼스트 UI 리부트 & QR 가계부 MVP (라이트 기본 + 다크/시스템 테마 전환, 하단 5탭 PWA 셸, 카메라 `BarcodeDetector`+`jsQR` / 사진 업로드 / 샘플 체험 QR 스캐너, 수동 1~45 번호판 채점, 무로그인 로컬 가계부 + 원클릭 클라우드 동기화, 배지/테두리 프로필 & 커뮤니티 피드, GitHub Pro 자동화 `.github/dependabot.yml`·`codeql.yml`·`CODEOWNERS`·PR 템플릿·`.gitattributes`) — `biome`/`tsc`/`vitest` 8 passed/`vite build` 통과
  - ✅ **Phase 4.5**: `lotto` → `guna` 전면 리브랜딩(`src/guna`, `guna` CLI, `GUNA_API_*`, `urn:guna:error:*`, `guna` DB), 불필요 캐시(`.pnpm-store`, `.coverage`) 정리, Recharts v3 업그레이드, `guna` DB·공식 1255회 데이터 초기화, 브랜드 아이콘 리뉴얼 & Pretendard Variable 전면 통일, GCP 배포 스크립트 JWT 시크릿/보안 쿠키 자동화, `compose.local.yaml` 포트 분리(`18080`), CodeQL 올그린 & PR #10 `main` 머지 완료, 사업성 전략서(`docs/business-plan.md`) 및 2027-01-01 런칭 일정 수립
  - ✅ **Phase 5**: 럭키 스튜디오(양력/음력 토글·오행 분포 바·행운 끝수·독식 지수 게이지 바·전체 번호 복사), 실전 OMR 1:1 마킹 뷰(`OmrSlipView` + Screen Wake Lock + 1게임 확대 스테퍼), 타임머신 1080×1350 이미지 공유 카드(`guna.kr` 워터마크 + Web Share API/PNG 저장), GPS 내 주변 1등 명당 레이더(`NearbyRetailersPanel` + 거점 6곳 프리셋 + 반경 필터 + 라이트/다크 지도 타일 + 카카오/네이버 길찾기), 2027 신년 배너 · 비침해 `AdSlot` · `PwaInstallBanner`, Dependabot `target-branch: "main"` 복원 & PR #11 `main` 머지 완료 — 프론트엔드 `biome`/`tsc`/`vitest` 16 passed/`vite build` 통과, 백엔드 `ruff`/`ty`/`pytest` 170 passed (97.87%)
  - ✅ **Phase 6**: Alembic `0005_battle_and_pots`(`weekly_battle_entries`, `lotto_pots`, `lotto_pot_entries`), 주간 예측 배틀(`/api/v1/battle/*` 자동 채점·포인트·명예의 전당), 단톡방 로또 팟(`/api/v1/pots/*` 무로그인 참여·초대 코드·세후 1인당 균등 분배·`?pot=CODE` 딥링크·OMR 뷰 연동), 커뮤니티 피드 고도화(인라인 댓글·작성/삭제·`free`/`number_share`/`win_cert` 3종 작성기·공용 미니 프로필 모달), Dependabot 묶음(`groups`) 설정 & PR #29 `main` 머지 및 GCP 재배포 완료 — 백엔드 `pytest` 172 passed (97.84%), 프론트엔드 `vitest` 18 passed
  - ✅ **Phase 6.5 (커뮤니티 중심 홈·인기글 강화)**: `GET /api/v1/community/posts?sort=popular|latest`(좋아요×2 + 댓글×3 가중 인기순), 홈 상단 **실시간 인기글 · 당첨 인증 쇼케이스** & **실시간 주간 예측 배틀(참여자 수·TOP 3)/단톡방 로또 팟 카드**, 하단 5번 탭 `MY·피드` → **`커뮤니티`** 승격 및 기본 탭 `피드` 전환(MY는 상단 아바타 & 4번째 서브탭), 피드 인기순/최신순 토글 & 공유 번호 원클릭 `OMR 보기`/`번호 복사`, PR #30 `main` 머지 완료 — 백엔드 `ruff`/`ty`/`pytest` 173 passed (97.84%), 프론트엔드 `biome`/`tsc`/`vitest` 18 passed/`vite build` 통과
  - ✅ **Launch Freeze (`feat/launch-2027-ready`, 2026-12-31)**: CodeQL Alert #4(`py/clear-text-logging-sensitive-data` on `src/guna/cli.py`) 해소, 공식 데이터 `draws.csv` 1256회 최신화, OG 배너(`web/public/og-image.png`, 1200×630) & Open Graph/Twitter 메타태그 + `robots.txt`, 법적 고지·약관/개인정보처리방침/건전성 모달(`LegalFooter.tsx`), PWA SW `guna-shell-v2` 캐시 갱신, Nginx `Permissions-Policy` 및 SW/manifest `no-cache` 헤더 강화 — 백엔드 `alembic check`/`ruff`/`ty`/`pytest` 173 passed (97.84%), 프론트엔드 `biome`/`tsc`/`vitest` 19 passed/`vite build` 통과
  - 🔜 **2027-01-01 공식 오픈 (최종 단계)**: `feat/launch-2027-ready` → `main` PR #31 머지 & CodeQL 0 알림 확인, GCP(`guna-518216`) 최종 `./deploy/gcp/deploy.sh` 재배포, (선택) 커스텀 도메인·카카오/구글 OAuth 키 연결

## 3. 저장소 구조

```text
src/guna/
  models.py, validate.py, scoring.py, cli.py
  ingest/        # 공식 API -> 미러 폴백 수집, CSV/스냅샷, 명당/당첨금
  db/            # SQLAlchemy 2 (sync/async), Alembic 대상 모델, idempotent 로더
  features/      # 합계·홀짝·번호대·연속번호 피처 추출
  stats/         # 무작위성 검정(randomness.py), 타임머신(timemachine.py)
  backtest/      # 워크포워드 백테스트 & 순열검정
  recommend/     # 안티크라우딩 Ridge(anticrowding.py), 럭키 스튜디오(lucky.py)
  retailers/     # 전국 1·2등 명당 집계·분석
  tickets/       # 동행복권 QR 파서·세후 실수령액·지급기한(qr.py)
  auth/          # Argon2id·JWT·Refresh Rotation·카카오/구글 OAuth2
  badges/        # QR 인증 배지·아바타 테두리·누적 칭호 집계(profile.py)
  api/           # FastAPI v1 (health, draws, analytics, recommendations, retailers, tickets, auth, users, ledger, community, battle, pots)
web/             # React 19 + Vite + Tailwind v4 + TanStack Query + Recharts v3 + openapi-fetch
deploy/          # Cloud Run Dockerfiles, Nginx 템플릿, GCP bootstrap/deploy 스크립트
docs/            # roadmap.md, business-plan.md, deploy-gcp.md
alembic/         # DB 마이그레이션 (현재 HEAD: 0005_battle_and_pots)
data/            # baseline_mirror_1-1253.json(수정 금지), processed/draws.csv
tests/           # pytest (브랜치 커버리지 95% 미만 실패)
```

## 4. 필수 개발 규칙 & 품질 게이트

### 데이터 무결성
- 회차는 1부터 빠짐·중복 없이 이어져야 하며, 이미 저장된 과거 회차는 변경하지 않습니다.
- `data/raw/baseline_mirror_1-1253.json`은 기준 스냅샷이므로 절대 수정하지 않습니다.
- `src/` 코드에서 표준 라이브러리 `random` 사용을 금지합니다(`ruff` `S311` 규칙). `numpy.random.default_rng` 또는 `hashlib.sha256` 기반 시드를 사용하세요.

### 백엔드 / 프론트엔드 검증 (Docker 기반)
```bash
# 1) 개발 컨테이너 기동 (Python 3.15 + uv + PostgreSQL 19)
docker compose up -d

# 2) OpenAPI 스키마 내보내기 및 백엔드 CI 전체
docker compose exec -T app sh -c "uv run guna api export-openapi && uv run ruff check . && uv run ruff format --check . && uv run ty check src tests && uv run pytest"

# 3) 프론트엔드 OpenAPI 타입 동기화 및 검증
docker run --rm -v "$PWD":/work -w /work/web node:22-alpine sh -c "corepack enable && corepack prepare pnpm@10 --activate && pnpm install --frozen-lockfile && pnpm gen:api && pnpm check && pnpm typecheck && pnpm test"
```

### API 계약 · 마이그레이션 · 보안 규칙
- API 스키마/라우터 변경 시 **반드시** `openapi.json`과 `web/src/api/schema.d.ts`를 함께 갱신합니다(`tests/test_api.py::test_committed_openapi_matches_app` 및 CI에서 검증).
- DB 스키마 변경 시 Alembic 마이그레이션 추가 후 `alembic upgrade head` 및 `alembic check`를 통과시킵니다.
- `.env`, `.env.prod`, `.env.gcp`, `.env.gcp.local`, `backups/` 등 시크릿/백업 파일은 절대 커밋하지 않습니다.
- 각 Phase 완료 시 짧은 기능 브랜치에 원자적 커밋을 남기고, **`AGENTS.md`의 "현재 진행 상태"와 `docs/roadmap.md`를 함께 업데이트**하세요.
- `main` 브랜치 머지는 CI 및 CodeQL 올그린 확인 후 PR로 진행합니다.
