# planning-skill

Claude Code용 기획 스킬 모음. 핵심은 **`/phm-planning`** 이다.

## /phm-planning 이란

요청을 그대로 문서로 정리하는 스킬이 아니다. 요청 뒤의 **실제 목적**을 찾고, 요청 그대로의 직접안과 **작동 원리가 다른 대안**을 비교하고, **적대적 검토**로 결함을 찾아 고친 뒤, 목적에 연결된 **실행 PLAN**과 재개 가능한 기록을 남긴다.

- 사용자가 정한 목적·필수 요구는 지키고, 사용자가 제시한 "방법"은 더 나은 길이 있으면 근거와 함께 제안한다(위임 근거 없이 몰래 바꾸지 않음).
- **Claude가 스스로 호출할 수 있다.** 방향을 잘못 잡으면 손실이 큰 상황(새 제품·기능 방향, 제시한 방법이 목적에 맞는지 의심, 여러 접근 간 선택, 여러 단계 작업 시작)에서만. 작은 수정·질문 답변·이미 합의된 계획의 실행에는 호출하지 않는다.
- 호출된 뒤에도 **기획의 기대 효과 vs 비용**을 먼저 판단한다. 가치가 없으면 기획하지 않고 원래 작업을 한다. 가치가 있으면 가장 가벼운 깊이부터(quick: 한 파일·질문 0~1개 → standard → deep: 독립 탐색·독립 검토).
- 자율 호출은 standard까지만 스스로 시작하고, deep의 추가 비용은 먼저 묻는다. 첫 줄에 기획부터 한다는 사실을 알리므로 "바로 해 줘"로 건너뛸 수 있다.
- 검토하지 않은 것을 했다고 쓰지 않는다. 미해결 결함이 있으면 `READY`라고 하지 않는다.

원본 명세: [`docs/spec/PHM-Planning-v1.3.md`](docs/spec/PHM-Planning-v1.3.md) · 설계 결정: [`docs/03-design-decisions.md`](docs/03-design-decisions.md) · 테스트 결과: [`tests/RESULTS.md`](tests/RESULTS.md)

## 사용법

```text
/phm-planning <요청>                 # 깊이 자동 선택
/phm-planning quick <요청>           # 작고 되돌리기 쉬운 일
/phm-planning standard <요청>
/phm-planning deep <요청>            # 기술 난제·큰 위험·독창성
/phm-planning resume [폴더]          # 이어하기 (폴더 생략 시 목록)
/phm-planning revise [폴더] <변경>   # 바뀐 부분만 갱신
/phm-planning review [폴더]          # 기획을 고치지 않고 검토만 (REVIEW-날짜.md)
```

자연어로 말해도 된다("어제 하던 기획 이어서 해줘"). 자동 호출을 원하지 않으면 `SKILL.md` 머리말에 `disable-model-invocation: true`를 추가하면 `/phm-planning`으로만 동작한다.

결과물은 git 루트(없으면 현재 폴더)의 `docs/phm-planning/<날짜>-<slug>/`에 생긴다.

| 파일 | 내용 |
|---|---|
| `PLAN.md` | 상태 머리말, 왜·목적·보호 요구, 선택과 이유, 실행 계획, 인수인계, 결정 기록 (기본은 이것 하나) |
| `RECORD.md` | 결정 기록이 길어질 때만 분리 (주로 deep) |
| `REVIEW-<날짜>.md` | review 모드 결과 |

상태: `READY`(실행 가능한 계획. 구현 완료 아님) / `DRAFT` / `WAITING_USER` / `BLOCKED` / `CANCELLED`

## 설치 (전역 = 모든 프로젝트에서 사용)

필요한 것: Claude Code, git. 다른 런타임·라이브러리·스크립트는 필요 없다(스킬은 Markdown 파일뿐).

먼저 저장소를 아무 곳에나 받는다:
```bash
git clone https://github.com/PHM820/planning-skill.git
cd planning-skill
```

**Windows (PowerShell)**
```powershell
robocopy skills\phm-planning "$env:USERPROFILE\.claude\skills\phm-planning" /MIR
```
**Windows (cmd)**
```bat
robocopy skills\phm-planning "%USERPROFILE%\.claude\skills\phm-planning" /MIR
```
- robocopy는 복사 성공 시에도 종료 코드 1을 낸다(0~7은 성공).
- `/MIR`은 대상 폴더를 저장소와 똑같이 맞춘다(지운 파일도 지움). 대상 `phm-planning` 폴더 안에 직접 만든 파일을 두지 말 것.

**Linux / macOS**
```bash
mkdir -p ~/.claude/skills && rm -rf ~/.claude/skills/phm-planning && cp -r skills/phm-planning ~/.claude/skills/
```

설치 후 Claude Code를 새로 열고 `/phm-planning`을 입력해 자동완성에 보이는지 확인한다.
`CLAUDE_CONFIG_DIR`로 설정 폴더를 바꿔 쓰고 있다면 `~/.claude` 대신 그 폴더를 쓴다.

### 프로젝트에만 설치
프로젝트 루트의 `.claude/skills/phm-planning/`에 같은 방식으로 복사한다. 팀과 공유하려면 커밋한다.
같은 이름이 전역과 프로젝트에 모두 있으면 **전역(개인)이 우선**한다.

## 업데이트

```bash
cd planning-skill
git pull
```
그다음 위 설치 명령을 그대로 다시 실행한다(`/MIR`·`rm -rf` 덕분에 지워진 파일도 정리된다). 이미 만든 기획 문서(`docs/phm-planning/`)는 프로젝트 쪽에 있으므로 영향 없다.

## 제거

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.claude\skills\phm-planning"   # PowerShell
```
```bat
rmdir /s /q "%USERPROFILE%\.claude\skills\phm-planning"
```
```bash
rm -rf ~/.claude/skills/phm-planning   # Linux / macOS
```
프로젝트에 생긴 `docs/phm-planning/` 기획 문서는 사용자의 산출물이라 지우지 않는다. 필요 없으면 직접 지운다.

## 다른 도구와 함께 쓰기 (선택, 의존 없음)

- **claude-code-harness (`/harness`)**: 프로젝트에 `.claude/verify.cmd`가 있으면 PLAN 작업의 합격 기준에 그 명령을 활용한다. 없어도 동작한다.
- **claude-code-delegate (`/delegate-all`)**: 실행을 그쪽에 맡기려면 PLAN 끝에 복붙용 `/delegate-all` 인자 블록을 만든다(목표·비범위·이미 정해진 답·마일스톤 후보). 넘긴 뒤 원본은 목적·설계 = phm 기획 폴더, 진행 상태 = delegate-all 파일. 실행 중 계획을 바꿔야 하면 `/phm-planning revise`.
- 선택형 질문 도구(AskUserQuestion)를 쓰지 않고 텍스트로 한 번에 묻는다. 기존 전역 훅과 충돌하지 않는다.

## 저장소 구조

```
skills/phm-planning/
  SKILL.md                    # 핵심 절차 (항상 로드)
  references/thinking-tools.md  # 사고 기법·독립 탐색 브리프 (막혔을 때만)
  references/red-team.md        # 적대적 검토 절차·검토자 브리프
  references/records.md         # 기록·PLAN 규칙·resume·revise
  templates/PLAN.md             # PLAN 틀 (결정 기록 섹션 포함)
docs/spec/                    # 원본 명세 v1.3
docs/01~03                    # 설계안, 구현 전 레드팀, 설계 결정 기록
docs/04-evaluation-summary.md # 평가 결과 요약 (먼저 읽기 좋음)
docs/05-root-cause-analysis.md # 스킬이 원칙 한 문단을 못 넘은 원인과 v0.6 변경
tests/                        # 효과 비교 프로토콜, 결과, 원자료(data/), 로컬 검증 체크리스트
```


## 로컬(Windows)에서 추가로 확인할 것

[`tests/LOCAL-CHECKLIST.md`](tests/LOCAL-CHECKLIST.md) 참고. 이 저장소의 테스트는 Linux 클라우드 컨테이너에서만 실행됐다.

