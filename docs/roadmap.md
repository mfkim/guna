# 구나 (guna) v2.1 마스터 로드맵 & 제품 설계

> **“찍으면 기록되고, 당첨되면 배지가 되는 내 손안의 로또 가계부”**
> 제작: `kmgu` · 저장소: `https://github.com/mfkim/guna.git` · GCP 프로젝트: `guna-518216`

---

## 1. 제품 전략 전환 (v2.1)

단순 번호 추천기·통계 차트는 재방문 동기가 약하고, 초기 로그인 벽과 빈 커뮤니티는 이탈을 유발합니다. 구나는 **매주 로또를 사는 사람의 실제 불편**을 해결하는 흐름으로 설계합니다.

1. **진입 (Hook · 무로그인)**
   - 로그인 없이 3초 만에 **QR 당첨확인 · 로컬 가계부 · 내 번호 독식 진단 · 타임머신 · 주변 명당 · 사주/꿈/기분 추천**을 바로 사용
2. **습관 (Habit · 토요일 밤)**
   - QR 스캔 한 번으로 **당첨 확인 + 세후 실수령액 + 자동 가계부(누적 투자/ROI/미수령 D-day)** 기록
3. **전환 & 커뮤니티 (Retention · 1초 소셜 로그인)**
   - 기록 기기 간 백업, **당첨 인증 배지·테두리 적립**, 주간 예측 배틀 참여 시 카카오/구글 1초 로그인으로 자연스럽게 전환
4. **바이럴 (Acquisition)**
   - 타임머신 결과 공유 카드, 링크 하나로 참여하는 친구/직장 단톡방 로또 팟

---

## 2. 모바일 퍼스트 IA & 비주얼 방향

- **비주얼 톤**: 토스/핀테크 스타일의 **밝은 라이트 모드 기본 + 다크 모드 전환**, Pretendard + `tabular-nums`, 엄지 영역 중심 터치 타깃, PWA 지원
- **하단 5탭 네비게이션**
  1. **홈**: 다음 추첨 카운트다운, 최신 회차 결과·1등 실수령액, 빠른 QR 스캔/번호 굴리기, 내 가계부 요약
  2. **QR / 가계부**: 모바일 카메라 QR 스캔, 수동 입력 채점, 구매·당첨 내역, 누적 투자 vs 회수율(ROI), 미수령 만료 D-day
  3. **추천**: **[데이터 랩]**(안티크라우딩 독식 지수 · 통계 필터) + **[럭키 스튜디오]**(생년월일시분 사주/오행 · 꿈 해몽 · 기분) + **OMR 1:1 마킹 뷰**
  4. **통계 / 명당**: 번호 빈도·무작위성 검정·백테스트, **내 번호 타임머신 시뮬레이터**, **내 주변 1등 명당 레이더(GPS)**
  5. **커뮤니티 / MY**: 당첨 인증 피드, 주간 예측 배틀·명예의 전당, 프로필(인증 배지·아바타 테두리), 소셜 계정 연동, 테마 전환

---

## 3. 당첨 인증 배지 · 아바타 테두리 · 누적 칭호 명세

### 3-1. 최고 인증 등수별 아바타 테두리 & 대표 배지
- **5등**: 에메랄드 링 + `5등` 배지
- **4등**: 사파이어 블루 링 + `4등` 배지
- **3등**: 골드 글로우 링 + `3등` 배지
- **2등**: 바이올렛 플래티넘 링 + `2등` 배지
- **1등**: 프리즘 다이아몬드 링 + `👑 1등 전설` 배지

### 3-2. 누적 당첨 횟수 칭호
`1회 (첫 손맛)` → `3회 (감 잡았구나)` → `10회 (단골 당첨러)` → `30회 (촉의 달인)` → `100회 (전설의 손)`

### 3-3. 화면 표시 규칙 (예: 4등 2회 + 5등 4회 인증 시)
- **커뮤니티 피드 / 댓글 / 랭킹 (컴팩트 1줄)**: `[사파이어 링(4등) 아바타] 닉네임 [4등·2] [총 6회]`
- **닉네임 탭 시 미니 프로필(바텀시트) & MY 페이지**: 등수별 전체 전적(`1등 0 · 2등 0 · 3등 0 · 4등 2 · 5등 4`), 누적 당첨금, 현재 칭호(`감 잡았구나 · 3회+ 달성`) + 다음 칭호(`단골 당첨러`, 10회)까지 진행률 게이지
- **중복 어뷰징 차단**: QR 고유 `ticket_fingerprint`(SHA-256) UNIQUE 제약으로 동일 복권 중복 인증 차단

---

## 4. 단계별 실행 현황

### ✅ v1 — 데이터 · 분석 기반 (`main`, `107e0af`)
- [x] 공식 API → 미러 폴백 수집(`ingest`), 품질 검증(`validate`), 1~1254회 데이터 적재
- [x] PostgreSQL 19 + Alembic (`0001`~`0003`: `draws`, `retailers`, `winning_retailers`, `predictions`, `analysis_snapshots`)
- [x] 피처 추출, 무작위성 검정 6종(Holm-Bonferroni), 워크포워드 백테스트, Ridge 안티크라우딩, 명당 분석
- [x] FastAPI v1 백엔드 + React v1 5탭 대시보드 + OpenAPI 3.1 / TypeScript 계약 자동 생성

### ✅ Phase 1 — v2.1 기획 · IA · 배지 설계
- [x] 브랜드명 **구나 (`guna`)** by `kmgu`, GitHub 레포 `guna` 전환
- [x] 무로그인 유틸리티 우선 → 소셜 로그인 전환 전략 및 배지/테두리 명세 확정

### ✅ Phase 2 — GCP 서버리스 운영 스택 (`acb2411`)
- [x] 우분투 홈서버(`10d2329`)에서 GCP 서울 리전(`asia-northeast3`)으로 전환
- [x] Cloud Run(`guna-web`, `guna-api`) + Cloud SQL(Postgres 17) + Cloud Run Jobs(`guna-migrate`, `guna-weekly-sync`) + Cloud Scheduler + Secret Manager + Artifact Registry
- [x] GitHub Actions WIF 자동 배포 워크플로(`.github/workflows/deploy-gcp.yml`) 및 [deploy-gcp.md](./deploy-gcp.md)
- [ ] *보류(의도적)*: 크레딧 절약을 위해 실제 GCP 첫 배포(`guna-518216`)는 Phase 4 MVP 완성 시점에 실행 권장 (원하면 선실행 가능)

### ✅ Phase 3A — 무로그인 유틸리티 백엔드 엔진 (`cbc4caf`)
- [x] 동행복권 QR 파서 · 허용 호스트 화이트리스트 · `ticket_fingerprint` · 세후 실수령액 · 지급 기한 (`src/lotto/tickets/qr.py`)
- [x] 타임머신 시뮬레이터 + 안티크라우딩 진단 + 공유 헤드라인 (`src/lotto/stats/timemachine.py`)
- [x] 구나 럭키 스튜디오: 생년월일시분 사주/오행 · 꿈 12종/자유 입력 · 기분 8종 (`src/lotto/recommend/lucky.py`)
- [x] 엔드포인트: `/api/v1/tickets/scan-qr`, `/api/v1/tickets/check`, `/api/v1/analytics/timemachine`, `/api/v1/recommendations/lucky`, `/api/v1/recommendations/lucky/presets`
- [x] `openapi.json` 및 `web/src/api/schema.d.ts` 동기화, `ruff`/`ty`/`pytest`(160 passed, 99.81%)/`biome`/`tsc`/`vitest` 통과

### ✅ Phase 3B — 회원 · 소셜 로그인 · 서버 가계부 · 배지 백엔드
- [x] Alembic `0004` 마이그레이션 (`0004_users_ledger_community`): `users`, `oauth_accounts`, `refresh_tokens`, `ticket_ledger`, `posts`, `comments`, `post_likes`
- [x] 이메일+비밀번호(Argon2id) + 카카오/구글 OAuth2 + JWT Access / HttpOnly Refresh Token Rotation(재사용 탐지 시 패밀리 전체 폐기)
- [x] 로컬 가계부 → 서버 계정 원클릭 배치 동기화 API (`/api/v1/ledger/sync`)
- [x] QR 당첨 기록 시 자동 채점·ROI·KST 미수령 D-day·인증 배지/최고 등수 테두리/누적 칭호 집계 API
- [x] 커뮤니티(당첨 인증·번호 공유·자유글·댓글/좋아요) CRUD API & 미니 프로필 조회 API
- [x] `openapi.json` 및 `web/src/api/schema.d.ts` 동기화, `alembic check`/`ruff`/`ty`/`pytest`(170 passed, 97.87% branch coverage)/`tsc`/`vitest`/`vite build` 통과

### ✅ Phase 4 — 구나 모바일 퍼스트 UI 리부트 & QR 가계부 MVP
- [x] 라이트 기본 + 다크/시스템 모드 디자인 시스템, 하단 5탭 모바일 셸 & 데스크톱 상단 내비, PWA 매니페스트·서비스 워커(`manifest.webmanifest`, `sw.js`, `icon.svg`)
- [x] 모바일 카메라 QR 스캐너(`BarcodeDetector` + `jsQR` 폴백) + 사진 업로드 + 직접 입력 + 빠른 샘플 체험 + 세후 실수령액·지급 기한 D-day 결과 카드
- [x] 수동 1~45 번호판 채점기(최대 5게임) + 무로그인 로컬 가계부(`localStorage`) + 로그인 시 원클릭 클라우드 동기화(`/api/v1/ledger/sync`)
- [x] 럭키 스튜디오(사주/꿈/기분) · 내 번호 타임머신 · 배지/아바타 테두리 프로필 · 당첨 인증 피드 기본 연동
- [x] GitHub Pro 저장소 자동화(`.gitattributes`, `CODEOWNERS`, `dependabot.yml`, `codeql.yml`, PR 템플릿)
- [x] `pnpm install --frozen-lockfile`, `biome check`, `tsc --noEmit`, `vitest`(8 passed), `vite build` 및 백엔드 CI(`pytest` 170 passed, 97.87%) 통과

### ✅ Phase 4.5 — `guna` 전면 리브랜딩 · 공식 데이터/DB 리셋 · 브랜딩/GCP 준비
- [x] `src/lotto` → `src/guna`, CLI `guna`, 환경변수 `GUNA_API_*`, 에러 URN `urn:guna:error:*`, Docker/DB `guna`, `web` 패키지명 `guna-web` 전면 통일
- [x] 불필요 캐시(`.pnpm-store`, `.coverage`) 정리 및 `recharts` v2 → **v3** 업그레이드
- [x] 로컬 PostgreSQL 19 `guna` DB 깨끗하게 재구축 및 공식 데이터(`dhlottery.co.kr` 1~1255회) 동기화 확인
- [x] 브랜드 아이콘(`icon.svg`) 트렌디 리뉴얼 & **Pretendard Variable** 단일 폰트 통일(JetBrains Mono 제거)
- [x] GCP `bootstrap.sh`/`deploy.sh` JWT 시크릿(`guna-jwt-secret`)·보안 쿠키·OAuth 환경변수 자동 연동 및 `compose.local.yaml` 포트(`18080`) 분리
- [x] Dependabot `target-branch: feat/v2-overhaul` 지정(구 `main` 대상 노이즈 PR 방지)
- [x] 사업성·수익화·규제 준수 전략서 [`docs/business-plan.md`](./business-plan.md) 작성 및 `README.md`/`AGENTS.md`/`docs/deploy-gcp.md` 최신화

### ✅ Phase 5 — 추천 2-트랙 고도화 · OMR · 타임머신 공유 카드 · GPS 명당
- [x] 럭키 스튜디오 UI 고도화: 양력/음력 토글, 오행(목·화·토·금·수) 분포 바 & 강한/보완 기운 배지, 행운 끝수 칩, 독식 지수 게이지 바 & 합계/홀짝/고번호 메타 칩, 전체 번호 복사
- [x] 실전 OMR 1:1 마킹 뷰 (`OmrSlipView.tsx`): 실제 용지 7×7 배치(A~E), 전체 보기 / 1게임 확대 스테퍼 모드, Screen Wake Lock 화면 유지 토글, 번호 복사 (럭키 스튜디오 & 안티크라우딩 랩 연동)
- [x] 타임머신 결과 이미지 공유 카드 (`TimeMachineShareCard.tsx`, `shareCard.ts`): 1080×1350 Canvas 2D 카드(`guna.kr · 내 손안의 로또 가계부` 워터마크), Web Share API Level 2 공유, PNG 저장 및 텍스트 복사 폴백
- [x] GPS 내 주변 1등 명당 레이더 (`NearbyRetailersPanel.tsx`, `geo.ts`): 현재 GPS + 주요 거점 6곳 프리셋, 반경(`1km`/`3km`/`5km`/`10km`/`전체`) 및 1등 배출점 필터, 라이트/다크 자동 전환 Leaflet 지도, 카카오맵/네이버지도 길찾기 연동
- [x] 수익화/전환 훅: 비침해 `AdSlot` 컴포넌트(홈 하단·QR 결과·타임머신 결과), `PwaInstallBanner`(Android `beforeinstallprompt` + iOS Safari 안내), 2027 신년 운세 진입 카드
- [x] 브랜치 정리(`feat/v2-overhaul` 삭제, PR #10 `main` 머지 반영) 및 `.github/dependabot.yml` `target-branch: "main"` 복원
- [x] 검증: `biome`/`tsc`/`vitest`(16 passed)/`vite build`, 백엔드 `ruff`/`ty`/`pytest`(170 passed, 97.87%) 통과

### ✅ Phase 6 — 커뮤니티 고도화 · 주간 예측 배틀 · 단톡방 로또 팟
- [x] Alembic `0005_battle_and_pots` 마이그레이션 (`weekly_battle_entries`, `lotto_pots`, `lotto_pot_entries`) 및 `alembic check` 통과
- [x] **주간 예측 배틀** (`/api/v1/battle/current`, `/entries`, `/leaderboard` + `BattlePanel.tsx`): 회차당 1조합 등록/수정, 마감 회차 `409` 차단, 추첨 후 멱등 자동 채점·포인트(1등 1,000P ~ 2개 적중 3P), 이번 주 출사표 & 명예의 전당(TOP 1~3 강조, 미니 프로필 연동)
- [x] **단톡방 로또 팟** (`/api/v1/pots`, `/mine`, `/{invite_code}`, `/{invite_code}/entries` + `PotPanel.tsx`, `potStorage.ts`): `secrets.choice` 초대 코드(8자리), 무로그인 참여/생성, `score_ticket_games` 기반 세후 총 당첨금 & 1인당 균등 분배액 자동 계산, `?pot=CODE` 딥링크 진입, 최근 방문 팟(`localStorage`), Web Share 공유 & OMR 마킹 뷰 연동
- [x] **당첨 인증 피드 고도화** (`MyCommunityTab.tsx`): MY·커뮤니티 4탭(`MY 프로필`·`당첨 피드`·`예측 배틀`·`로또 팟`), 인라인 댓글 스레드 조회/작성/삭제, 본인 게시글 삭제, 3종 작성기(`자유` · `번호 공유` 1~3게임 선택기 · `당첨 인증` QR 검증 복권 선택기), 공용 미니 프로필 모달
- [x] 홈 화면 소셜 하이라이트 카드(주간 예측 배틀 · 단톡방 로또 팟 바로가기) 및 OpenAPI/TypeScript 계약 동기화
- [x] 검증: 백엔드 `alembic check`/`ruff`/`ty`/`pytest`(172 passed, 97.84%), 프론트엔드 `biome`/`tsc`/`vitest`(18 passed)/`vite build` 통과

### ✅ Phase 6.5 — 커뮤니티 중심 홈 · 인기글 정렬 · 공유 번호 UX 강화
- [x] `GET /api/v1/community/posts?sort=popular|latest` 인기순 정렬 API (좋아요×2 + 댓글×3 가중치) 및 OpenAPI/TS 계약 동기화
- [x] 홈 화면 전면 개편 (`HomeTab.tsx`): **실시간 인기글 · 당첨 인증 쇼케이스**(토글·`HOT` 배지·작성자 배지/테두리·글 클릭 시 댓글 자동 오픈), **실시간 주간 예측 배틀(참여자 수·TOP 3) & 단톡방 로또 팟** 카드, 히어로 `커뮤니티` 바로가기
- [x] 내비게이션 승격 (`App.tsx`, `MyCommunityTab.tsx`): 5번 탭 `커뮤니티`로 변경 및 기본 서브탭 `피드` 전환(`피드`·`예측 배틀`·`로또 팟`·`MY`), 헤더 아바타로 `MY` 1탭 접근, 피드 `인기순`/`최신순` 토글, 공유 번호 원클릭 **`OMR 보기` / `번호 복사`**
- [x] 검증: 백엔드 `ruff`/`ty`/`pytest`(173 passed, 97.84%), 프론트엔드 `biome`/`tsc`/`vitest`(18 passed)/`vite build` 통과

### ✅ Launch Freeze (2026-12-31, `feat/launch-2027-ready`)
- [x] **CodeQL Alert #4 (`HIGH`) 해소**: `src/guna/cli.py` 저번호 비중/배수 지표로 정규화 출력하여 오탐 제거 (API 스키마 변경 없음)
- [x] **공식 시드 데이터 최신화**: `data/processed/draws.csv` 1~1256회 공식 데이터 동기화 (`baseline_mirror_1-1253.json` 미수정)
- [x] **소셜 공유 & SEO**: `1200×630` OG 배너(`web/public/og-image.png`), `index.html` Open Graph/Twitter Card 메타태그, `web/public/robots.txt`
- [x] **법적 신뢰 · AdSense/OAuth 심사 대비**: `LegalFooter.tsx` (비공식/확률 동일/1336 상담전화 고지 + `이용약관`·`개인정보처리방침`·`건전성·면책 고지` 모달)
- [x] **PWA & Nginx 런칭 하드닝**: `sw.js` `guna-shell-v2` 캐시 갱신, Nginx `Permissions-Policy` (`camera=(self), geolocation=(self), microphone=()`) 및 `/sw.js`·`/manifest.webmanifest` `no-cache` 헤더 추가
- [x] 검증: 백엔드 `alembic check`/`ruff`/`ty`/`pytest`(173 passed, 97.84%), 프론트엔드 `biome`/`tsc`/`vitest`(19 passed)/`vite build` 통과

### 🔜 2027-01-01 공식 오픈 (최종 단계)
- [ ] `feat/launch-2027-ready` → `main` PR #31 머지 & CodeQL 0 알림 확인
- [ ] GCP(`guna-518216`) 최종 `./deploy/gcp/deploy.sh` 재배포
- [ ] (선택) 커스텀 도메인(`guna.kr`) 매핑 · 카카오/구글 OAuth 키 연결 · 실기기 최종 확인

---

## 5. 2027-01-01 신년 런칭 카운트다운 일정 (D-1)

| 날짜 | 목표 | 핵심 작업 |
|---|---|---|
| **12/27** | **GCP 배포 · PR #10/#11/#29/#30 머지 완료 ✅** | `guna-web`/`guna-api`/`guna-pg`/자동 수집 스케줄러 가동 (`latest_round: 1256`), Phase 5/6/6.5 전체 `main` 머지 완료 |
| **12/31 (오늘)** | **런칭 프리즈 완료 ✅** | CodeQL #4 해소, `draws.csv` 1256회 최신화, OG 배너/SEO, 약관·개인정보처리방침 푸터/모달, PWA v2 & Nginx 보안 헤더 강화 (`feat/launch-2027-ready`) |
| **2027-01-01 (내일)** | 🚀 **공식 오픈** | PR #31 머지 & GCP 최종 재배포 → *"2027 첫 로또, 사주·띠로 뽑고 올해 가계부 시작하자!"* → **1/2(토) 1257회 첫 추첨 피크** |

---

## 6. 브랜치 & 머지 전략

- **머지 완료**: PR #10(`feat/v2-overhaul`), PR #11(`feat/phase5-experience`), PR #29(`feat/phase6-social`), PR #30(`feat/community-first-home`) 모두 `main` 머지 및 브랜치 정리 완료, `.github/dependabot.yml` 묶음 설정 적용 완료.
- **최종 런칭 브랜치**: `feat/launch-2027-ready` 작업 완료, PR #31 머지 및 GCP 최종 재배포만 남았습니다.
- **동기화 원칙**: 다른 PC에서 이어서 작업하기 전에 항상 `origin`에 푸시해 두세요.
