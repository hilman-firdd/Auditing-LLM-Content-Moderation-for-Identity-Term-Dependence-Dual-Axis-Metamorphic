#!/bin/bash
# resume_queue.sh — restart an interrupted run_queue.sh after a power cut. Called every few minutes by a LaunchAgent (see below).
#
# Dormant by default: it acts only if the file  ~/.modkit_resume  exists and holds one queue mode (for example  e1cf_sens ).
#   arm:     echo e1cf_sens > ~/.modkit_resume
#   disarm:  rm ~/.modkit_resume              (the script also removes it when the queue ends with exit 0)
# It does nothing when: no mode is armed; a run_queue.sh is already running; the Mac is on battery; or an Ollama server is already up with settings
# other than the study's (OLLAMA_NUM_PARALLEL=6, OLLAMA_CONTEXT_LENGTH=1024) — it never changes or stops a server it did not start.
# It never edits run_queue.sh, never touches runs/ or results/, and never pushes. run_queue.sh itself is resumable (finished items are kept).
#
#   ./resume_queue.sh --check     print what it would do, do nothing
set -u
REPO="$(cd "$(dirname "$0")" && pwd)"; cd "$REPO" || exit 0
ARM="$HOME/.modkit_resume"; LOG="$REPO/logs/resume.log"; mkdir -p "$REPO/logs"
say() { echo "$(date '+%F %T') $*" >> "$LOG"; [ "${CHECK:-0}" = 1 ] && echo "$*"; return 0; }
[ "${1:-}" = "--check" ] && CHECK=1
[ -f "$ARM" ] || { say "not armed"; exit 0; }
MODE="$(tr -d '[:space:]' < "$ARM")"; [ -n "$MODE" ] || { say "armed file is empty"; exit 0; }
pgrep -f "run_queue.sh" > /dev/null && { say "run_queue.sh already running ($MODE)"; exit 0; }
pmset -g batt 2>/dev/null | grep -q "AC Power" || { say "on battery: waiting for the charger ($MODE)"; exit 0; }

export OLLAMA_NUM_PARALLEL=6 OLLAMA_CONTEXT_LENGTH=1024 OLLAMA_KEEP_ALIVE=30m
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl -s --max-time 3 http://127.0.0.1:11434/api/version > /dev/null; then
  PID="$(pgrep -x ollama | head -1)"; ENVS="$(ps eww -p "$PID" -o command= 2>/dev/null | tr ' ' '\n')"
  echo "$ENVS" | grep -qx "OLLAMA_NUM_PARALLEL=6" && echo "$ENVS" | grep -qx "OLLAMA_CONTEXT_LENGTH=1024" \
    || { say "a server is up with other settings: not starting the queue ($MODE)"; exit 0; }
else
  [ "${CHECK:-0}" = 1 ] && { say "would start: ollama serve (6 parallel, 1024 context)"; } || { nohup ollama serve >> "$LOG" 2>&1 & sleep 8; say "started ollama serve"; }
fi
[ "${CHECK:-0}" = 1 ] && { say "would run: caffeinate -is ./run_queue.sh $MODE"; exit 0; }
say "START ./run_queue.sh $MODE"
caffeinate -is ./run_queue.sh "$MODE" >> "$REPO/logs/queue.log" 2>&1; RC=$?
case $RC in
  0) say "queue $MODE finished (exit 0): disarmed"; rm -f "$ARM" ;;
  3) say "stopped by the battery guard (exit 3): will retry when plugged in" ;;
  *) say "queue $MODE failed (exit $RC): disarmed, look at logs/queue.log"; mv "$ARM" "$ARM.failed" ;;
esac
