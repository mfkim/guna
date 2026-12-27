## 변경 요약 (Summary)

<!-- 어떤 문제를 해결하거나 어떤 기능을 추가했는지 간단히 적어주세요. -->

## 체크리스트 (Checklist)

- [ ] **API 계약**: 백엔드 스키마/라우터 변경 시 `openapi.json`과 `web/src/api/schema.d.ts`를 함께 갱신했습니다.
- [ ] **DB 마이그레이션**: 모델 변경 시 Alembic 마이그레이션을 추가하고 `alembic upgrade head` & `alembic check`를 통과했습니다.
- [ ] **모바일 UI & 테마**: 라이트 모드 기본 / 다크 모드 전환과 모바일 뷰포트(`360px` 이상)에서 레이아웃을 확인했습니다.
- [ ] **테스트 & 품질 게이트**: 백엔드(`ruff`, `ty`, `pytest`) 및 프론트엔드(`pnpm check`, `pnpm typecheck`, `pnpm test`, `pnpm build`)를 통과했습니다.
- [ ] **보안**: 시크릿/토큰/백업 파일이 포함되지 않았으며, 데이터 스냅샷(`data/raw/baseline_mirror_1-1253.json`)을 수정하지 않았습니다.

## 스크린샷 / 검증 메모 (Optional)
