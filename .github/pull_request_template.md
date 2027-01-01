## 변경 요약

<!-- 어떤 문제를 해결하거나 어떤 기능을 추가했는지 간단히 적어주세요. -->

## 체크리스트

- [ ] **브랜드**: 사용자 화면에 `(guna)` 영문 병기 없이 순수 한글 **`구나`**만 사용했습니다.
- [ ] **모바일 UX**: 입력창(`input`/`textarea`/`select`) `16px` 이상, 가로 스크롤 없음, 라이트/다크 대비를 확인했습니다.
- [ ] **API 계약**: API 스키마 변경 시 `api/openapi.json`과 `web/src/api/schema.d.ts`를 함께 갱신했습니다.
- [ ] **DB 마이그레이션**: 모델 변경 시 Alembic 마이그레이션을 추가하고 `alembic upgrade head && alembic check`를 통과했습니다.
- [ ] **테스트**: 백엔드(`ruff`, `ty`, `pytest`) 및 프론트엔드(`pnpm check`, `pnpm typecheck`, `pnpm test`, `pnpm build`)를 통과했습니다.
