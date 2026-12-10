#!/bin/bash
S=/tmp/claude-0/s/518104649596/scratchpad/final
D=$S/$1; rm -rf $D; mkdir -p $D; cd $D; git init -q
TASK="$(cat $S/task.txt)"
case $1 in
 P) P="$TASK

$(cat $S/principle.txt)";;
 K) mkdir -p .claude/skills && cp -r /home/user/planning-doc-skill/skills/phm-planning .claude/skills/; P="/phm-planning deep $TASK";;
esac
T0=$(date +%s)
timeout 5400 claude -p "$P" --model opus --max-budget-usd 25 --output-format stream-json --verbose --allowedTools "Read,Write,Edit,Glob,Grep,Bash,Agent,WebSearch,WebFetch,Skill" > _stream.jsonl 2>_stderr.txt
echo "exit $? sec $(( $(date +%s)-T0 ))" >> _stderr.txt
python3 - <<'PY'
import json
cost=0;turns=0;agents=0;tools={}
for l in open('_stream.jsonl'):
    try:d=json.loads(l)
    except:continue
    if d.get('type')=='assistant':
        for c in d['message'].get('content',[]):
            if c.get('type')=='tool_use':
                tools[c['name']]=tools.get(c['name'],0)+1
    if d.get('type')=='result': cost=d.get('total_cost_usd',0);turns=d.get('num_turns')
open('_cost.txt','w').write(f'cost {cost:.3f} turns {turns} tools {tools}')
PY
