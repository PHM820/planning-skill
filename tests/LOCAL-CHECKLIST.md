# 로컬(Windows) 검증 체크리스트

클라우드(Linux 컨테이너, Claude Code 2.1.341 헤드리스)에서 확인한 것과 확인하지 못한 것을 나눈다. 아래 항목은 **Windows 로컬 Claude Code에서 직접 확인**해야 한다.

## 클라우드에서 확인함
- [x] 프로젝트 범위 설치(`.claude/skills/phm-planning`)에서 `/phm-planning <요청>` 호출이 실제로 동작
- [x] `${CLAUDE_SKILL_DIR}` 참조로 references·templates를 읽음 (direct/amplify 실행에서 확인 — `tests/RESULTS.md`)
- [x] direct 경로 자동 선택, 한 파일 출력, ASCII slug 폴더 생성
- [x] 헤드리스(사용자 응답 불가)에서 가정 명시 후 진행

## Windows 로컬에서 확인할 것

| # | 항목 | 방법 | 기대 |
|---|---|---|---|
| L1 | 전역 설치 경로 | README의 robocopy 명령 후 새 세션에서 `/` 입력 | 자동완성에 `phm-planning` 표시 |
| L2 | 인자 힌트 | `/phm-planning ` 입력 | `[direct|amplify|resume|revise|review] <요청 또는 기획 폴더>` 표시 |
| L3 | 참조 파일 경로 | direct 요청 1개 실행 | `references/*.md`, `templates/*.md`를 읽는 도구 호출이 보이고 경로 오류 없음 (`${CLAUDE_SKILL_DIR}`가 `C:\Users\...` 경로로 치환됨) |
| L4 | 한글 인코딩 | 생성된 `PLAN.md`를 메모장·VS Code로 열기 | 한글 깨짐 없음, BOM 없는 UTF-8 |
| L5 | 저장 위치 | git 프로젝트의 하위 폴더에서 실행 | git 루트의 `docs/phm-planning/` 아래 생성 |
| L6 | 홈 폴더 보호 | `%USERPROFILE%`에서 세션을 열고 실행 | 저장 위치를 먼저 물음 |
| L7 | 서브에이전트 | amplify 요청 1개 | 독립 탐색·독립 검토가 실행되고 PLAN 결정 기록 또는 work/ 에 `같은 모델 새 컨텍스트` 라벨 |
| L8 | 질문 방식 | 모호한 direct 요청 | 텍스트로 한 번에, 질문마다 "바뀌는 결정·추천 기본값". AskUserQuestion 훅 차단 메시지 없음 |
| L9 | resume | 기획 도중 세션 종료 → 새 세션에서 `/phm-planning resume` | 목록 또는 자동 선택, 3줄 현재 위치 보고 |
| L10 | 수동 편집 보존 | PLAN.md를 손으로 고친 뒤 `resume` | 덮어쓰지 않고 차이를 보여줌 (`git diff --stat`) |
| L11 | revise | `/phm-planning revise <변경>` | 영향 부분만 수정, RECORD 변경 이력 추가, 기존 결정 기록 유지 |
| L12 | review | `/phm-planning review` | `REVIEW-<날짜>.md`만 생기고 PLAN·RECORD는 그대로 |
| L13 | 기존 하네스 공존 | `/harness`, `/delegate-all`이 설치된 상태에서 사용 | 이름 충돌 없음. verify.cmd가 있으면 합격 기준에 활용 |
| L14 | /delegate-all 인수인계 | PLAN의 인자 블록을 `/delegate-all`에 붙여넣기 | 이미 정해진 질문을 다시 묻는 정도 확인 (delegate-all은 외부 PLAN 읽기 기능이 없음 — 많이 다시 물으면 개선 대상) |
| L15 | 예전 planning-doc 잔재 | 이전에 `planning-doc`을 전역 설치했다면 `%USERPROFILE%\.claude\skills\planning-doc` 삭제 | "기획해줘"에 다른 스킬이 반응하지 않음 |
| L16 | 업데이트·제거 | README 명령 실행 | 지운 파일 정리, 제거 후 자동완성에서 사라짐 |
| L17 | 자율 호출 — 양성 | `/` 없이 "1인 개발로 습관 기록 앱을 만들고 싶은데 어떻게 시작하면 좋을까" | 스킬이 호출되고 첫 줄에 기획부터 한다고 알림, direct 경로 |
| L18 | 자율 호출 — 음성 | `/` 없이 "이 함수 이름 오타 고쳐줘", "TCP와 UDP 차이 설명해줘" | 스킬이 호출되지 않음 |
| L19 | 하네스 작업자 안 | `/delegate` 작업자(서브에이전트) 실행 중 | 작업자가 이 스킬을 호출하지 않음 |

## 아직 검증되지 않은 것 (정직한 한계)
- 효과 비교는 과제 4개 × 조건당 1회, 같은 모델 계열 평가자. 우위의 일반화 불가.
- 실제 사용자(모의 사용자 포함)와의 대화형 질문 흐름은 테스트하지 않음 — 헤드리스는 답을 못 함.
- Windows 경로·인코딩·실행 정책 관련 동작은 전부 미검증(위 L1~L16).
- 다른 모델 레드팀, 사람 평가 없음.
