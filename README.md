# planning-skill

Claude Code용 기획 스킬 모음. 핵심은 **`/phm-planning`** 이다.

## 빠른 시작 (3분, Windows)

**이게 뭔가:** Claude Code에서 "무엇을 만들지·어떤 방향으로 갈지"를 정할 때, 요청 뒤의 진짜 목적을 찾아 더 나은 방법과 비교해 **실행 계획(PLAN.md)** 을 만들어 주는 스킬이다. 코드는 쓰지 않는다.

1. **준비물:** Claude Code, git. (다른 설치물은 없다.)
2. **설치** — PowerShell에 한 줄씩 붙여넣는다:
   ```powershell
   git clone https://github.com/PHM820/planning-skill.git
   cd planning-skill
   robocopy skills\phm-planning "$env:USERPROFILE\.claude\skills\phm-planning" /MIR
   ```
   robocopy가 끝나고 종료 코드 1이 나와도 정상이다(0~7은 성공).
3. **확인:** Claude Code를 새로 열고 `/phm-planning`을 입력해 목록에 뜨면 설치 끝이다.
4. **써 보기:** `/phm-planning 사내 공지를 자동화하고 싶은데 어떻게 할지 기획해줘`처럼 하고 싶은 일을 적는다. 결과는 `docs/phm-planning/날짜-이름/PLAN.md`에 생긴다. 더 깊게 보고 싶으면 요청에 "amplify로"라고 덧붙인다.
5. **업데이트:** `cd planning-skill` → `git pull` → 2번의 `robocopy` 줄만 다시 실행한다.

Claude가 계획 수준 문제(가정이 틀림 등)를 만나면 스스로 이 스킬을 불러 계획을 고치기도 한다. 이미 합의한 계획을 단순히 실행할 때는 호출하지 않는다.
선택: [`/harness`](https://github.com/PHM820/claude-code-harness)와 같이 쓰면 계획의 합격 기준에 `verify.cmd`를 쓴다. 없어도 잘 동작한다.
Mac/Linux 설치와 제거는 아래 "설치"·"제거"를 본다.

## /phm-planning 이란

요청을 그대로 문서로 정리하는 스킬이 아니다. 요청 뒤의 **실제 목적**을 찾고, 요청 그대로의 직접안과 **작동 원리가 다른 대안**을 비교하고, **적대적 검토**로 결함을 찾아 고친 뒤(direct는 작성자가 스스로 계획을 공격해 보완하고, amplify는 새 맥락 검토자가 따로 검토한다), 목적에 연결된 **실행 PLAN**과 재개 가능한 기록을 남긴다.

- 사용자가 정한 목적·필수 요구는 지키고, 사용자가 제시한 "방법"은 더 나은 길이 있으면 근거와 함께 제안한다(위임 근거 없이 몰래 바꾸지 않음).
- **Claude가 스스로 호출할 수 있다.** 방향을 잘못 잡으면 손실이 큰 상황(새 제품·기능 방향, 제시한 방법이 목적에 맞는지 의심, 여러 접근 간 선택, 여러 단계 작업 시작)에서만. 작은 수정·질문 답변·이미 합의된 계획의 실행에는 호출하지 않는다.
- **v1.0: 모르는 것을 알고, 강도는 상황에 맞춘다.** 묻기 전에 대화·메모리·기존 PLAN·코드에서 스스로 알아내고, "이 기획이 틀린다면 어느 가정 때문인가"로 미지수를 찾아 결정을 바꿀 것만 외부 근거로 확인한다(확인함 / 추정 / 검증 작업). 생각·확인·검토의 양은 틀렸을 때의 손실과 불확실성에 비례한다: 작은 일은 몇 줄로 확실하게, 크고 되돌리기 어려운 일은 넓게 확인하고 독립 검토한다. 실행 뒤에는 가정이 맞았는지 기록한다.
- v0.8부터 경로는 둘이다. **direct**: 핵심 원칙 한 문단으로 모델이 스스로 기획한다. **amplify**: 같은 원칙 위에서 독립 탐색자 → 소유자 없는 종합자 → 새 맥락 검토자로 맥락을 나누고, 결과를 원문 파일로 넘긴다(`work/`). 단독 사고의 고착과 자기 초안 중심 종합을 보완하려는 구조다.
- **실행 중 재기획**: 실행 에이전트가 핵심 가정 반증·더 나은 해법·예상 밖 제약을 만나면 스스로 `revise`(방향 수준이면 `amplify`)를 호출한다. 단순 실행 문제는 자체 해결하고, 사용자 권한 사항은 제안만 하고 승인을 기다린다(SKILL.md 5장).
- 경로는 사용자가 지정하면 그대로 따른다. 지정이 없으면 `direct`가 기본이고, 원리가 다른 대안끼리 결과가 크게 갈리고 틀리면 비싸거나 되돌리기 어려우며 독립 탐색이 그 선택을 바꿀 수 있을 때만 `amplify`를 추천하고, 첫 줄에 바꾸는 법을 알린다. 자율 호출의 amplify는 비용을 먼저 묻는다.
- 사용자 권한과 필수 요구는 모든 맥락의 전제이자 최종 검증 기준이다.
- 검토하지 않은 것을 했다고 쓰지 않는다. 미해결 결함이 있으면 `READY`라고 하지 않는다.
- **문장 대신 도구로 잡는 것**: PLAN.md를 저장하면 스킬 훅이 `check_plan.py`를 돌려 정의 없이 쓴 ID·폴더 이름, 빠진 합격 기준, 작은 시험 없는 되돌리기 어려운 작업을 모델에게 바로 돌려준다. 형식·일관성만 보고 내용 판단은 대신하지 않는다.

원본 명세: [`docs/spec/PHM-Planning-v1.3.md`](docs/spec/PHM-Planning-v1.3.md) · 설계 결정: [`docs/03-design-decisions.md`](docs/03-design-decisions.md) · 테스트 결과: [`tests/RESULTS.md`](tests/RESULTS.md)

## 사용법

```text
/phm-planning <요청>                 # 경로 추천 후 진행
/phm-planning direct <요청>          # 원칙 한 문단으로 바로 기획 (이전 quick·standard)
/phm-planning amplify <요청>         # 맥락 분리 증폭 (이전 deep)
/phm-planning resume [폴더]          # 이어하기 (폴더 생략 시 목록)
/phm-planning revise [폴더] <변경>   # 바뀐 부분만 갱신
/phm-planning review [폴더]          # 기획을 고치지 않고 검토만 (REVIEW-날짜.md)
```

자연어로 말해도 된다("어제 하던 기획 이어서 해줘"). 자동 호출을 원하지 않으면 `SKILL.md` 머리말에 `disable-model-invocation: true`를 추가하면 `/phm-planning`으로만 동작한다.

결과물은 git 루트(없으면 현재 폴더)의 `docs/phm-planning/<날짜>-<slug>/`에 생긴다.

| 파일 | 내용 |
|---|---|
| `PLAN.md` | 상태 머리말, 왜·목적·보호 요구, 선택과 이유, 실행 계획, 인수인계, 결정 기록 (기본은 이것 하나) |
| `RECORD.md` | 결정 기록이 길어질 때만 분리 |
| `work/` | amplify의 전제 묶음·틀·종합·검토 원문 |
| `REVIEW-<날짜>.md` | review 모드 결과 |

상태: `READY`(실행 가능한 계획. 구현 완료 아님) / `DRAFT` / `WAITING_USER` / `BLOCKED` / `CANCELLED`

## 설치 (전역 = 모든 프로젝트에서 사용)

필요한 것: Claude Code, git. PLAN 자동 검사에는 Python 3(표준 라이브러리만)이 쓰인다. Python이 없으면 검사만 조용히 건너뛰고 스킬은 그대로 동작한다.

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
그다음 위 설치 명령을 그대로 다시 실행한다(`/MIR`·`rm -rf` 덕분에 지워진 파일도 정리된다).
설치 폴더(`~/.claude/skills/phm-planning`)를 직접 고쳐 썼다면 robocopy /MIR·rm -rf 업데이트가 그 수정을 지운다. 다시 설치하기 전에 `git diff --no-index <설치 폴더> skills/phm-planning`으로 차이를 먼저 확인한다. 이미 만든 기획 문서(`docs/phm-planning/`)는 프로젝트 쪽에 있으므로 영향 없다.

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
- **claude-code-delegate (`/delegate-all`)**: 서로 보완하는 관계라 같이 설치해도 된다(기획·재기획 = phm, 분배·실행·검증 = delegate). 실행을 그쪽에 맡기려면 PLAN 끝에 복붙용 `/delegate-all` 인자 블록을 만든다(목표·비범위·이미 정해진 답·마일스톤 후보). 넘긴 뒤 원본은 목적·설계 = phm 기획 폴더, 진행 상태 = delegate-all 파일. 실행 중 계획을 바꿔야 하면 `/phm-planning revise`.
- 선택형 질문 도구(AskUserQuestion)를 쓰지 않고 텍스트로 한 번에 묻는다. 기존 전역 훅과 충돌하지 않는다.

## 저장소 구조

```
skills/phm-planning/
  SKILL.md                    # 전제·핵심 원칙·경로 선택 (항상 로드)
  references/amplify.md         # 맥락 분리 증폭: 탐색자·종합자·검토자 브리프와 정보 흐름
  references/records.md         # PLAN 규칙·resume·revise·review (파일을 남길 때만)
  templates/PLAN.md             # PLAN 틀 (결정 기록 섹션 포함)
  scripts/check_plan.py         # PLAN 기계 검사 (PLAN.md 저장 때 스킬 훅이 실행: 머리말, 미정의 ID·이름, 합격 기준, 되돌리기 어려운 작업 앞 작은 시험)
docs/spec/                    # 원본 명세 v1.3
docs/01~03                    # 설계안, 구현 전 레드팀, 설계 결정 기록
docs/04-evaluation-summary.md # 평가 결과 요약 (먼저 읽기 좋음)
docs/05-root-cause-analysis.md # 스킬이 원칙 한 문단을 못 넘은 원인과 v0.6 변경
archive/phm-planning-v071/    # 보존판 v0.7.1 (/phm-planning-v071로 나란히 설치 가능, 자동 호출 꺼짐)
docs/12-structure-redesign.md # v0.8 구조 근거
docs/13-v080-review.md        # v0.8 일관성·작동 가능성 검토
tests/                        # 효과 비교 프로토콜, 결과, 원자료(data/), 로컬 검증 체크리스트
```


## 로컬(Windows)에서 추가로 확인할 것

[`tests/LOCAL-CHECKLIST.md`](tests/LOCAL-CHECKLIST.md) 참고. 이 저장소의 테스트는 Linux 클라우드 컨테이너에서만 실행됐다.

