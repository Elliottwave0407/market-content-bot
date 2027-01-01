#!/usr/bin/env bash
# Second lane for annual reports (1 Jan 2027): a second free model with its own limit, about 25 times faster than the first one.
# 2 Jan 2027: FY26 first, from the smallest company upwards (the newest year feeds the checkers; the first lane starts at the largest and manages only a few), then FY25. Starts itself again while reports are left and no results season is on.
R="${GITHUB_REPOSITORY:-Elliottwave0407/market-content-bot}"
git pull -q --rebase --autostash 2>/dev/null
if python3 scripts/season.py 2>/dev/null | grep -qi "peak"; then echo "results season: resting"; exit 0; fi
n=$(gh api "repos/$R/actions/workflows/ar-deep.yml/runs?per_page=20" -q "[.workflow_runs[]|select(.status!=\"completed\" and .id!=${GITHUB_RUN_ID:-0} and (.display_title|test(\"super\")))]|length" 2>/dev/null || echo 0)
[ "${n:-0}" -gt 0 ] && { echo "second lane already running"; exit 0; }
a=$(python3 scripts/ar_deep_remaining.py 2025 | tail -1); b=$(python3 scripts/ar_deep_remaining.py 2026 | tail -1); echo "left FY25 $a, FY26 $b"
if [ "${b:-0}" -gt 25 ]; then fy=2026; elif [ "${a:-0}" -gt 25 ]; then fy=2025; else echo "nothing left"; exit 0; fi
gh api -X POST "repos/$R/actions/workflows/ar-deep.yml/dispatches" -f ref=main -f "inputs[fy]=$fy" -f 'inputs[dry]=0' -f 'inputs[maxn]=400' -f 'inputs[budget_min]=100' -f 'inputs[model]=super' -f 'inputs[chunk]=15000' -f 'inputs[outer]=7' && echo "started FY$fy"
