# CLAUDE_MAP — planning-skill

Claude Code 기획 스킬 저장소. 핵심은 `/phm-planning`(목적 중심 기획 → 대안 → 레드팀 → 실행 PLAN).

| 기능 | 경로 | 설명 |
|---|---|---|
| /phm-planning 본체 | `skills/phm-planning/SKILL.md` | 자율 호출 조건(description·when_to_use), 기획 가치 판단, 호출 해석, 깊이 선택, quick 경로, standard/deep 루프, 기각 테스트, 상태·권한 |
| standard/deep | `skills/phm-planning/references/standard-deep.md` | 선택 사고 도구 표, 상세 원칙, PLAN 산출물, 무거운 기획 장치, resume·revise·review |
| 사고 기법 | `skills/phm-planning/references/thinking-tools.md` | 막힌 지점별 기법, 독립 탐색 브리프 |
| 레드팀 | `skills/phm-planning/references/red-team.md` | 검토 강도, 방식 라벨, 공격 관점, 검토자 브리프, review 모드 |
| 기록·재개 | `skills/phm-planning/references/records.md` | 문서 책임, PLAN 형식, /delegate-all 인수인계, resume, revise |
| 템플릿 | `skills/phm-planning/templates/` | PLAN.md |
| 명세·설계 기록 | `docs/spec/`, `docs/01~03` | 원본 명세 v1.3, 설계안, 구현 전 레드팀, 설계 결정 |
| 테스트 | `tests/` | 효과 비교 프로토콜·결과, Windows 로컬 체크리스트 |

규칙: 파일은 BOM 없는 UTF-8. 스킬 내부 파일 참조는 `${CLAUDE_SKILL_DIR}`만 쓴다(절대경로 금지). 스크립트·외부 의존성 추가 금지(필요성이 실측으로 확인될 때만).
