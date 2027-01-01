#!/bin/bash
# The live results reader runs day and night, so it also watches the clock: if the firm clock has not run for 25 minutes, start it from here.
# Runs in the background of results-poll.yml. Needs GH_TOKEN and GITHUB_REPOSITORY. ONCE=1 looks one time and ends (test).
END=$((SECONDS + ${GUARD_MIN:-335} * 60)); W=firm-clock.yml
while [ $SECONDS -lt $END ]; do
  L=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/$W/runs?per_page=1" -q '.workflow_runs[0].created_at' 2>/dev/null)
  if [ -n "$L" ]; then
    AGE=$(( ($(date -u +%s) - $(date -u -d "$L" +%s)) / 60 ))
    if [ $AGE -ge ${GUARD_LIMIT:-25} ]; then
      gh api -X POST "repos/$GITHUB_REPOSITORY/actions/workflows/$W/dispatches" -f ref=main -f 'inputs[by]=guard' >/dev/null 2>&1 && echo "$(date -u +%H:%M) clock silent for $AGE min: started it" || echo "$(date -u +%H:%M) clock silent for $AGE min: start failed"
    else echo "$(date -u +%H:%M) clock fine, last run $AGE min ago"; fi
  fi
  [ "$ONCE" = 1 ] && exit 0
  sleep 600
done
