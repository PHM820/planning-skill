"""Mechanical checks for a phm-planning PLAN.md. Standard library only.

usage: python check_plan.py <PLAN.md>
A sub-PLAN may have a header line `상위: <parent PLAN.md path from project root>[, ...]`;
IDs defined in the parent(s) count as defined in the sub-PLAN (parent not found: skipped).
exit 0: no ERROR (WARN lines may remain) / 1: ERROR found / 2: usage or read error

ERROR = must fix before reporting. WARN = look and either fix or keep with a reason.
Checks what prose self-review keeps missing: header shape, references to IDs and
folder-like names that are never defined, tasks without acceptance criteria,
and hard-to-reverse tasks that name no earlier small trial.
Hook mode: python check_plan.py --hook  (PostToolUse stdin JSON; acts only on
.../phm-planning/<folder>/PLAN.md; on ERROR prints to stderr and exits 2 so Claude sees it).
"""
import os
import re
import sys
from pathlib import Path

STATES = {"READY", "DRAFT", "WAITING_USER", "BLOCKED", "CANCELLED"}
HEADER = ["상태", "경로", "목적", "다음 행동", "미결정", "마지막 검토", "갱신"]
COMMON = set("RGTASDQWCPMUKFBE")  # usual ID prefixes; others count only if defined
ID_RE = re.compile(r"(?<![A-Za-z0-9_-])([A-Z]{1,2})-(\d{1,3})(?![0-9A-Za-z])")
NAME_RE = re.compile(r"(?<![0-9A-Za-z_\-가-힣])(\d{2}_[^\s`'\"|()\[\]{},.:;!?<>/\\]+)")
PARTICLE = re.compile(r"(으로|에서|까지|부터|에는|에|로|는|은|이|가|을|를|의|도|와|과)$")


def names(s):
    """Folder-like names. Example file names (two or more '_') are not folder names."""
    out = []
    for n in NAME_RE.findall(s):
        if n.count("_") >= 2:
            continue
        out.append(PARTICLE.sub("", n) if len(PARTICLE.sub("", n)) > 3 else n)
    return out


def strip_comments(t):
    return re.sub(r"<!--.*?-->", "", t, flags=re.S)


def defined_ids(lines):
    """IDs defined by a heading, a table's first cell, a list item start, or a table cell."""
    defined = set()
    # definitions: a heading, a table's first cell, or the start of a list item
    for l in lines:
        for pat in (r"^\s*#{1,6}\s+\**([A-Z]{1,2})-(\d{1,3})\b",
                    r"^\s*\|\s*\**([A-Z]{1,2})-(\d{1,3})\**\s*\|",
                    r"^\s*(?:[-*]|\d+\.)\s+\**([A-Z]{1,2})-(\d{1,3})\b"):
            mm = re.match(pat, l)
            if mm:
                defined.add((mm.group(1), int(mm.group(2))))
    # inline definitions, only where a table defines things:
    #   "| **필수 요구 R-1** | ..."  (bold label of the first cell)
    #   "| **필수 요구** | R-1 신사업 매출 ..."  (ID opening a cell, followed by words)
    #   "... ・ B-2 주력 고객 ..."  (ID after a list separator inside a cell)
    for l in lines:
        if not l.lstrip().startswith("|"):
            continue
        for pat in (r"^\s*\|\s*\*\*[^|*]*?([A-Z]{1,2})-(\d{1,3})\*\*\s*\|",
                    r"\|\s*\**([A-Z]{1,2})-(\d{1,3})\**[:\s]+\**[\"“'「]?(?=[가-힣A-Za-z]{2})",
                    r"[・;]\s*([A-Z]{1,2})-(\d{1,3})\s+[\"“'「]?(?=[가-힣A-Za-z]{2})"):
            for mm in re.finditer(pat, l):
                defined.add((mm.group(1), int(mm.group(2))))
    return defined


def parent_defined(t, path):
    """IDs defined in the PLAN(s) named by a `상위:` header line. Unfound parents are skipped."""
    out = set()
    m = re.search(r"^상위:\s*(.+)$", t, re.M)
    if not m or not path:
        return out
    for raw in re.split(r"[,，]", m.group(1)):
        raw = raw.strip().strip("`")
        if not raw:
            continue
        cands = [Path(raw)] + [a / raw for a in Path(path).resolve().parents]
        for c in cands:
            if c.is_file():
                try:
                    out |= defined_ids(strip_comments(c.read_text(encoding="utf-8")).splitlines())
                except (OSError, UnicodeDecodeError):
                    pass
                break
    return out


def check(text, path=None):
    errs, warns = [], []
    t = strip_comments(text)
    lines = t.splitlines()

    # 1. header: seven keys in order near the top, valid state
    top = lines[:25]
    pos = []
    for k in HEADER:
        idx = next((i for i, l in enumerate(top) if l.startswith(k + ":")), None)
        if idx is None:
            errs.append(f"머리말에 `{k}:` 줄이 없다")
        pos.append(idx)
    found = [p for p in pos if p is not None]
    if found != sorted(found):
        errs.append("머리말 순서가 다르다: " + " / ".join(HEADER))
    m = re.search(r"^상태:\s*(\S+)", t, re.M)
    if m and m.group(1) not in STATES:
        errs.append(f"상태 값 `{m.group(1)}`은 다섯 값(READY|DRAFT|WAITING_USER|BLOCKED|CANCELLED) 중 하나가 아니다")
    m = re.search(r"^경로:\s*(\S+)", t, re.M)
    if m and not re.match(r"(direct|amplify)\b", m.group(1)):
        errs.append(f"경로 값 `{m.group(1)}`은 direct 또는 amplify로 시작해야 한다")

    # code blocks and tree lines count as definitions for names
    in_code, def_text, prose = False, [], []
    for l in lines:
        if l.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or re.match(r"\s*[├└│]", l):
            def_text.append(l)
        else:
            prose.append(l)

    # 2. IDs: defined here or, in a sub-PLAN, in a parent PLAN named by `상위:`
    defined = defined_ids(lines) | parent_defined(t, path)
    def_prefix = {p for p, _ in defined}
    missing = {}
    for i, l in enumerate(lines, 1):
        for mm in ID_RE.finditer(l):
            p, n = mm.group(1), int(mm.group(2))
            if (p in COMMON or p in def_prefix) and (p, n) not in defined:
                missing.setdefault(mm.group(0), i)
    for k, i in sorted(missing.items(), key=lambda x: x[1]):
        errs.append(f"{i}행: `{k}`를 참조하지만 정의한 곳(제목·표 첫 칸·목록 첫머리)이 없다")

    # 3. folder-like names (e.g. 90_보관): used in prose but never shown in a structure
    defined_names = set(names("\n".join(def_text)))
    for l in lines:
        mm = re.match(r"^\s*\|\s*`?(\d{2}_[^\s`|]+)`?\s*\|", l)
        if mm:
            defined_names.add(mm.group(1))
    if defined_names:  # only when the plan defines a naming structure at all
        seen = {}
        for i, l in enumerate(lines, 1):
            if l in def_text:
                continue
            for name in names(l):
                if name not in defined_names:
                    seen.setdefault(name, i)
        for k, i in sorted(seen.items(), key=lambda x: x[1]):
            errs.append(f"{i}행: 이름 `{k}`이 구조(코드 블록·트리·표)에 정의되어 있지 않다")

    # 4. each task section has an acceptance line
    tasks = list(re.finditer(r"^###\s+([A-Z]{1,2}-\d{1,3}[a-z]?)(?![0-9A-Za-z])[^\n]*$", t, re.M))
    for j, mm in enumerate(tasks):
        end = tasks[j + 1].start() if j + 1 < len(tasks) else len(t)
        body = t[mm.end():end]
        body = re.split(r"^#{1,2}\s", body, flags=re.M)[0]
        if not re.search(r"합격|완료 조건|판정", body):
            errs.append(f"작업 {mm.group(1)}에 합격 기준이 없다")

    # 5. a task declared hard to reverse names an earlier small trial (or why it is skipped)
    order = [mm.group(1) for mm in tasks]
    for j, mm in enumerate(tasks):
        end = tasks[j + 1].start() if j + 1 < len(tasks) else len(t)
        body = re.split(r"^#{1,2}\s", t[mm.end():end], flags=re.M)[0]
        r = re.search(r"^\s*[-*]\s*되돌리기:\s*(.*)$", body, re.M)
        if not r:  # optional: only hard-to-reverse tasks declare it
            continue
        v = r.group(1)
        if v.startswith("어려움"):
            refs = [x for x in re.findall(r"[A-Z]{1,2}-\d{1,3}[a-z]?(?![0-9A-Za-z])", v) if x in order]
            if not refs and "생략" not in v:
                errs.append(f"작업 {mm.group(1)}: 되돌리기 어려움인데 먼저 할 작은 시험(작업 ID)도 생략 이유도 없다")
            for x in refs:
                if order.index(x) >= j:
                    errs.append(f"작업 {mm.group(1)}: 작은 시험 {x}가 이 작업보다 뒤에 있다")
    return errs, warns


def is_plan_path(path):
    return bool(re.search(r"docs[\\/]phm-planning[\\/](?:[^\\/]+[\\/])+PLAN\.md$", path))


def hook():
    import json
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    path = (data.get("tool_input") or {}).get("file_path") or ""
    if not is_plan_path(path):
        return 0
    try:
        errs, _ = check(Path(path).read_text(encoding="utf-8"), path)
    except (OSError, UnicodeDecodeError):
        return 0
    log = os.environ.get("PHM_PLAN_HOOK_LOG")
    if log:  # evaluation only: proves the hook ran
        import datetime
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now().isoformat(timespec='seconds')}\t{path}\t{len(errs)}\n")
    if not errs:
        return 0
    sys.stderr.write("PLAN 검사(check_plan.py) 오류 — 고친 뒤 계속하라:\n" + "\n".join("- " + e for e in errs) + "\n")
    return 2


def main():
    for st in (sys.stdout, sys.stderr):  # Windows consoles default to cp949 etc.
        st.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:] == ["--hook"]:
        return hook()
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        text = Path(sys.argv[1]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"ERROR 읽기 실패: {e}")
        return 2
    errs, warns = check(text, sys.argv[1])
    for e in errs:
        print("ERROR", e)
    for w in warns:
        print("WARN", w)
    print("PASS" if not errs else f"{len(errs)} error(s)", f"/ {len(warns)} warning(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
