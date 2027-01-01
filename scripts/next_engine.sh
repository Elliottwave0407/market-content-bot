#!/usr/bin/env bash
# One NVIDIA-using engine at a time. Called at the end of every engine run (and by the watchdog).
# usage: next_engine.sh <caller>   env: GH_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID
# Rule: if any engine is running or queued (other than this run), do nothing (it will call this script when it ends).
# Otherwise start the next engine that still has work, round-robin after the caller: nse-ingest -> reread -> ppt-ingest.
R="$GITHUB_REPOSITORY"; ME="${GITHUB_RUN_ID:-0}"; CALLER="${1:-}"
busy() { gh api "repos/$R/actions/workflows/$1.yml/runs?per_page=20" -q "[.workflow_runs[]|select(.status!=\"completed\" and .id!=$ME and (.display_title|test(\"super\")|not))]|length" 2>/dev/null || echo 9; }      # runs of the second annual-report lane (other model, own limit) do not count
for w in concall-extract concall-nse-ingest concall-reread ppt-ingest concall-supplement ar-read ar-deep past-read; do
  b=$(busy $w); echo "$w busy=$b"
  if [ "$b" -gt 0 ]; then echo "another engine is running or queued: not starting one now"; exit 0; fi
done
# call-links in its reading mode uses the same AI lane (its finding mode does not and may run beside the others)
b=$(gh api "repos/$R/actions/workflows/call-links.yml/runs?per_page=10" -q "[.workflow_runs[]|select(.status!=\"completed\" and .id!=$ME and (.display_title|test(\"read\")))]|length" 2>/dev/null || echo 0); if [ "${b:-0}" -gt 0 ]; then echo "call-links is reading: not starting one now"; exit 0; fi
# start a run; GitHub sometimes answers 500 (31 Dec 2026: the old-call reader stood still for 90 minutes), so try again unless the run did start
disp() { for i in 1 2 3 4 5; do gh "$@" && return 0; sleep $((i * 20)); [ "$(busy "$e")" != "0" ] && { echo "$e did start"; return 0; }; echo "start of $e failed, try $((i + 1))"; done; return 1; }
left() { python3 -c "import json;d=json.load(open('$1'));print(d.get('remaining',0) if d.get('progressed',0)>0 else 0)" 2>/dev/null || echo 0; }
order=(concall-extract concall-nse-ingest concall-reread concall-supplement ppt-ingest ar-read ar-deep call-links past-read)
start=0; for i in "${!order[@]}"; do [ "${order[$i]}" = "$CALLER" ] && start=$(( (i + 1) % ${#order[@]} )); done
for k in 0 1 2 3 4 5 6 7 8; do
  e="${order[$(( (start + k) % ${#order[@]} ))]}"
  case "$e" in
    concall-extract)    t=$(gh api "repos/$R/actions/workflows/concall-extract.yml/runs?per_page=1" -q '.workflow_runs[0].created_at' 2>/dev/null); age=$(( $(date +%s) - $(date -d "${t:-2000-01-01T00:00:00Z}" +%s) )); if [ "$age" -gt 10800 ]; then n=1; else n=0; fi ;;
    concall-nse-ingest) n=$(left store/concall_coverage/_ingest_state.json) ;;
    concall-reread)     n=$(left store/concall_reread/_state_v3.json) ;;
    concall-supplement) n=$(left store/concall_supp/_state.json) ;;
    ppt-ingest)         n=$(left store/ppt_facts/_state.json) ;;
    ar-read)            n=$(python3 scripts/ar_remaining.py 2>/dev/null || echo 0) ;;
    call-links)         n=$(left store/concall_facts_link/_state.json) ;;
    past-read)          n=$(left store/past_listing/_state.json); AR=$(( $(python3 scripts/ar_deep_remaining.py 2>/dev/null || echo 0) + $(python3 scripts/ar_deep_remaining.py 2025 2>/dev/null || echo 0) )); if [ "$AR" -gt 0 ]; then echo "past-read waits: $AR annual reports first (Mayank, 1 Jan 2027)"; n=0; fi ;;
    ar-deep)            n=$(python3 scripts/ar_deep_remaining.py 2>/dev/null || echo 0); FYA=2026; if [ "$n" -eq 0 ]; then n=$(python3 scripts/ar_deep_remaining.py 2025 2>/dev/null || echo 0); FYA=2025; fi ;;
  esac
  echo "$e remaining=$n"
  if [ "$n" -gt 0 ]; then
    sleep 15
    case "$e" in
      concall-extract)    disp api -X POST repos/$R/actions/workflows/concall-extract.yml/dispatches -f ref=main -f 'inputs[budget_min]=60' -f 'inputs[workers]=6' ;;
      concall-nse-ingest) disp api -X POST repos/$R/actions/workflows/concall-nse-ingest.yml/dispatches -f ref=main -f 'inputs[dry]=0' -f 'inputs[maxn]=0' -f 'inputs[budget_min]=150' -f 'inputs[workers]=6' -f 'inputs[statuses]=nse_only,bse_listed_missing,covered_but_skipped' ;;
      concall-reread)     disp api -X POST repos/$R/actions/workflows/concall-reread.yml/dispatches -f ref=main -f 'inputs[dry]=0' -f 'inputs[maxn]=0' -f 'inputs[budget_min]=150' -f 'inputs[workers]=6' -f 'inputs[schema_v]=3' ;;
      concall-supplement) disp api -X POST repos/$R/actions/workflows/concall-supplement.yml/dispatches -f ref=main -f 'inputs[n]=400' -f 'inputs[budget_min]=100' -f 'inputs[workers]=6' -f 'inputs[auto]=1' ;;
      ar-read)            disp api -X POST repos/$R/actions/workflows/ar-read.yml/dispatches -f ref=main -f 'inputs[dry]=0' -f 'inputs[maxn]=700' -f 'inputs[budget_min]=100' ;;
      ar-deep)            disp api -X POST repos/$R/actions/workflows/ar-deep.yml/dispatches -f ref=main -f 'inputs[dry]=0' -f "inputs[fy]=$FYA" -f 'inputs[maxn]=120' -f 'inputs[budget_min]=110' ;;
      call-links)         disp api -X POST repos/$R/actions/workflows/call-links.yml/dispatches -f ref=main -f 'inputs[mode]=read' -f 'inputs[budget_min]=60' ;;
      past-read)          disp api -X POST repos/$R/actions/workflows/past-read.yml/dispatches -f ref=main ;;
      ppt-ingest)         disp api -X POST repos/$R/actions/workflows/ppt-ingest.yml/dispatches -f ref=main -f 'inputs[dry]=0' -f 'inputs[maxn]=0' -f 'inputs[budget_min]=100' -f 'inputs[workers]=8' ;;
    esac && echo "started $e"
    exit 0
  fi
done
echo "no engine has work left"
