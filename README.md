# lotto

한국 로또 6/45 데이터 프로젝트. 목표는 번호 예측이 아니라 **"예측이 왜 안 되는지를 데이터로 검증하고, 그 위에 쓸 만한 도구를 만드는 것"** 입니다.

## 빠른 시작

```bash
uv sync                 # Python 3.15 + 의존성 (.python-version 참고)
uv run pytest           # 테스트 (커버리지 95% 미만이면 실패)
uv run ruff check . && uv run ruff format --check . && uv run ty check src tests

uv run lotto verify                    # 저장된 CSV 검증
uv run lotto ingest                    # 공식 API -> 실패 시 미러 폴백, 검증 후 저장
uv run lotto score predictions/1254.json   # 예측 로그 채점 (해당 회차 수집 후)
```

## 데이터

| 경로 | 내용 | Git |
|---|---|---|
| `data/raw/baseline_mirror_1-1253.json` | 최초 기준 스냅샷 (1~1253회, 변경 금지) | 커밋 |
| `data/processed/draws.csv` | 정제된 전체 이력 (회차, 추첨일, 번호 6개, 보너스) | 커밋 |
| `data/raw/snapshots/` | 수집 때마다 저장되는 원본 응답 + `manifest.jsonl` (sha256) | 무시 |

### 소스

1. **공식**: `https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do?srchLtEpsd=all` (브라우저 User-Agent + `Referer` 필요)
2. **폴백**: 공개 미러 `jinhom6225/lotto-results` (`docs/lotto_v1.json`)

예전 `common.do?method=getLottoNumber&drwNo=N` 주소는 2026년 사이트 개편 후 JSON을 주지 않으므로 지원하지 않습니다.
공식 API는 영구 제공이 보장되지 않기 때문에 스키마가 바뀌면 `ParseError`로 멈추고 기존 파일은 보존합니다.

## 품질 규칙 (하나라도 어기면 저장하지 않음)

- 회차가 1부터 빠짐·중복 없이 이어질 것
- 번호 6개는 1~45, 중복 없음, 오름차순, 보너스는 본번호와 겹치지 않을 것
- 추첨일은 토요일이며 `2002-12-07 + 7일 × (회차-1)` 과 일치할 것
- 미래 날짜 금지 (한국 시간 기준)
- **이미 저장된 과거 회차와 새로 받은 데이터가 다르면 거부** (과거 결과는 바뀌지 않으므로 소스 이상 신호)

## 예측 로그 규칙

`predictions/<회차>.json` 은 **추첨 전에 커밋·푸시**합니다. 추첨 후 수정하지 않습니다 (사전 등록).
추첨 결과 수집 후 `lotto score predictions/<회차>.json` 으로 채점합니다.

## 구조

```
src/lotto/
  models.py         # Draw, 상수, 추첨 일정
  validate.py       # 품질 규칙, 과거 데이터 대조(reconcile)
  ingest/           # sources(공식·미러) / store(CSV·스냅샷) / pipeline
  scoring.py        # 1~5등 판정
  cli.py            # lotto ingest | verify | score
tests/              # pytest (HTTP 는 MockTransport 로 격리)
predictions/        # 추첨 전 예측 로그
```

## 로드맵

1. ✅ 뼈대 · 수집(`ingest`) · 검증 · 테스트
2. `features` / `stats`: 합계·홀짝·번호대 피처, 카이제곱·런 검정·자기상관
3. `backtest`: 전략 vs 무작위 (순열검정)
4. DB(PostgreSQL) 적재, API(FastAPI), 웹 프론트
5. GitHub Actions 주간 자동 수집
