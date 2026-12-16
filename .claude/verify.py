"""planning-skill checks. exit 0 pass / 1 fail."""
import re, sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
skill = root / "skills" / "phm-planning"
errs = []

md = list(skill.rglob("*.md"))
if not md:
    errs.append("no skill files")
for f in md:
    b = f.read_bytes()
    if b.startswith(b"\xef\xbb\xbf"):
        errs.append(f"BOM: {f.relative_to(root)}")
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        errs.append(f"not utf-8: {f.relative_to(root)}")
        continue
    if re.search(r"[A-Za-z]:[\\/]Users|/Users/|/home/", t):
        errs.append(f"absolute path: {f.relative_to(root)}")
    for ref in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([\w./-]+\.md)", t):
        if not (skill / ref).exists():
            errs.append(f"missing ref {ref} in {f.relative_to(root)}")

s = skill / "SKILL.md"
if s.exists():
    t = s.read_text(encoding="utf-8")
    if not re.search(r"^name: phm-planning\s*$", t, re.M):
        errs.append("SKILL.md name")
    # keep the always-loaded file light (R-3: simple tasks stay cheap)
    # the frontmatter hooks block is run by the harness, not read by the model
    body = re.sub(r"^hooks:\n(?:[ \t]+.*\n)+", "", t, flags=re.M)
    if len(body.encode("utf-8")) > 11500:
        errs.append(f"SKILL.md too large: {len(body.encode('utf-8'))} bytes > 11500 (hooks block excluded)")
    if "check_plan.py" not in t:
        errs.append("SKILL.md hooks: check_plan.py hook missing")

tpl = skill / "templates" / "PLAN.md"
if tpl.exists():
    m = re.search(r"^상태: (\S+)", tpl.read_text(encoding="utf-8"), re.M)
    if not m or m.group(1) not in {"READY", "DRAFT", "WAITING_USER", "BLOCKED", "CANCELLED"}:
        errs.append("template status value")

# check_plan.py: each fixture must give the expected error count
cp = skill / "scripts" / "check_plan.py"
fx = root / "tests" / "check_plan"
if cp.exists() and fx.exists():
    import importlib.util, json
    spec = importlib.util.spec_from_file_location("check_plan", cp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name, want in json.loads((fx / "expected.json").read_text(encoding="utf-8")).items():
        got, _ = mod.check((fx / name).read_text(encoding="utf-8"))
        if len(got) != want:
            errs.append(f"check_plan {name}: {len(got)} error(s), expected {want}: {got}")
    sp = fx / "sub_pair" / "docs" / "phm-planning" / "p"  # sub-PLAN sees the parent's IDs via `상위:`
    for rel, want in (("sub-a/PLAN.md", 0), ("sub-b/PLAN.md", 1)):
        got, _ = mod.check((sp / rel).read_text(encoding="utf-8"), str(sp / rel))
        if len(got) != want:
            errs.append(f"check_plan sub_pair/{rel}: {len(got)} error(s), expected {want}: {got}")
    for pth, want in (("x/docs/phm-planning/a/PLAN.md", True), ("x/docs/phm-planning/a/sub-b/PLAN.md", True),
                      ("x/skills/phm-planning/templates/PLAN.md", False)):
        if mod.is_plan_path(pth) != want:
            errs.append(f"is_plan_path({pth}) expected {want}")
elif cp.exists():
    errs.append("check_plan.py has no fixtures (tests/check_plan)")

for e in errs:
    print("FAIL", e)
print("PASS" if not errs else f"{len(errs)} error(s)")
sys.exit(1 if errs else 0)
