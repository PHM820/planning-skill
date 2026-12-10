# CLAUDE_MAP — planning-skill

Claude Code 기획 스킬 저장소. 핵심은 `/phm-planning`(원칙 중심 기획 + 맥락 분리 증폭 → 실행 PLAN).

| 기능 | 경로 | 설명 |
|---|---|---|
| /phm-planning 본체 | `skills/phm-planning/SKILL.md` | 전제(권한·필수 요구·바닥), 핵심 원칙 한 문단, 경로 선택(direct/amplify, 사용자 지정 우선), 끝 보고 |
| amplify | `skills/phm-planning/references/amplify.md` | 전제 묶음, 독립 탐색자·종합자·검토자 브리프, 원문 파일 전달, 결과 처리, 최종 검증 |
| 기록·재개 | `skills/phm-planning/references/records.md` | 문서 책임, 위치·상태, PLAN 형식, /delegate-all 인수인계, resume·revise·review |
| 템플릿 | `skills/phm-planning/templates/` | PLAN.md |
| 보존판 | `archive/phm-planning-v071/` | v0.7.1 (git 태그 v0.7.1, 로컬) |
| 명세·설계 기록 | `docs/spec/`, `docs/01~13` | 원본 명세 v1.3, 설계안, 구현 전 레드팀, 설계 결정 |
| 테스트 | `tests/` | 효과 비교 프로토콜·결과, Windows 로컬 체크리스트 |

규칙: 파일은 BOM 없는 UTF-8. 스킬 내부 파일 참조는 `${CLAUDE_SKILL_DIR}`만 쓴다(절대경로 금지). 스크립트·외부 의존성 추가 금지(필요성이 실측으로 확인될 때만).
