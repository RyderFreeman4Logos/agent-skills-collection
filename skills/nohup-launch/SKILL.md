---
name: nohup-launch
description: Launch long-running commands in background via nohup, immune to Claude Code session death. Use when starting training, inference, rsync, or any process that must survive beyond the current conversation.
user-invocable: true
---

# Nohup Launch Skill

Launch a command as a true background process that survives Claude Code crashes, compaction, and session ends.

## Problem

Claude Code's Bash tool intercepts `nohup ... &` commands, wrapping them in its own process management. This prevents the actual command from running as an independent daemon — if Claude Code dies, the process dies too.

## Solution

Use the `scripts/bg.sh` wrapper (or create one if missing) that:
1. Runs as a **foreground** script from Claude Code's perspective
2. Internally uses `nohup ... &` to launch the real command
3. Waits 3 seconds and verifies the child is alive
4. Exits cleanly, leaving the child running independently

## Usage

When the user asks to run a long-running command (training, inference, data processing, rsync, etc.):

### Step 1: Ensure bg.sh exists

Check for `scripts/bg.sh` in the project. If missing, create it:

```bash
cat > scripts/bg.sh << 'BGEOF'
#!/bin/bash
# Launch a command in background with nohup, immune to parent death.
# Usage: scripts/bg.sh <logfile> <command...>
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "Usage: $0 <logfile> <command...>" >&2
  exit 1
fi

LOGFILE="$1"; shift
mkdir -p "$(dirname "$LOGFILE")"

nohup "$@" >> "$LOGFILE" 2>&1 &
PID=$!
echo "Launched PID=$PID, log=$LOGFILE"

sleep 3
if kill -0 "$PID" 2>/dev/null; then
  echo "Process $PID is alive"
  exit 0
else
  echo "ERROR: Process $PID died. Last 20 lines:" >&2
  tail -20 "$LOGFILE" >&2
  exit 1
fi
BGEOF
chmod +x scripts/bg.sh
```

### Step 2: Launch via bg.sh

```bash
bash scripts/bg.sh <logfile> <command...>
```

Examples:

```bash
# Training
bash scripts/bg.sh log/simpo_train.log uv run python scripts/train_simpo.py --config config.toml

# Heretic optimization
bash scripts/bg.sh log/heretic.log bash -c 'cd /path/to/heretic && LLM_JUDGE_API_KEY=xxx uv run heretic'

# Validation
bash scripts/bg.sh log/validate.log uv run python scripts/validate_chosen.py --input in.jsonl --output out.jsonl

# rsync (wrap in bash -c for pipes/redirects)
bash scripts/bg.sh log/rsync.log rsync -az --partial src/ user@host:dst/
```

### Step 3: Set up monitoring

After launch, set a background check:

```bash
# 30 min check for training
sleep 1800 && echo "=== CHECK $(date) ===" && ps -p <PID> > /dev/null 2>&1 && echo "alive" && tail -5 <logfile> || echo "DEAD"
```

Run with `run_in_background: true`.

## SSH Remote Execution

When launching on a remote host via SSH, the process MUST be fully detached from the SSH session.
A plain `ssh host 'nohup cmd &'` is **NOT safe** — the process may die when SSH disconnects.

### Correct pattern: SSH + disown

```bash
ssh obj@gb10 'bash -c "cd /path/to/workdir && nohup cmd >> /absolute/path/log.log 2>&1 & disown; echo PID=\$!"'
```

Key requirements:
1. **`disown`** after `&` — removes the job from the shell's job table, preventing SIGHUP on SSH disconnect
2. **Absolute paths** for everything — SSH default cwd is `$HOME`, relative paths resolve wrong
3. **`bash -c`** wrapper — ensures `disown` is available (not all shells support it)
4. **No bg.sh on remote** — bg.sh runs locally; for remote, inline the nohup+disown pattern

### Remote bg.sh alternative

If `scripts/bg.sh` exists on the remote host, use it via SSH:

```bash
ssh obj@gb10 'bash /absolute/path/to/scripts/bg.sh /absolute/path/log.log cmd arg1 arg2'
```

But the bg.sh on the remote host MUST also use `disown`:

```bash
nohup "$@" >> "$LOGFILE" 2>&1 & disown
PID=$!
```

### Verification after SSH launch

Always verify the remote process is alive after launching:

```bash
# Launch
ssh obj@gb10 'bash -c "cd /work && nohup uv run heretic >> /work/log.log 2>&1 & disown; echo PID=\$!"'
# Verify (separate SSH connection)
ssh obj@gb10 'ps -p <PID> -o pid,stat,comm && tail -3 /work/log.log'
```

### Environment variables in SSH

Pass env vars inside the `bash -c` string, not outside:

```bash
# CORRECT
ssh obj@gb10 'bash -c "cd /work && LLM_JUDGE_API_KEY=xxx nohup uv run heretic >> log.log 2>&1 & disown; echo PID=\$!"'

# WRONG (env var may not propagate through SSH)
ssh obj@gb10 "LLM_JUDGE_API_KEY=xxx bash -c '...'"
```

## Key rules

- **Local commands**: ALWAYS use `bash scripts/bg.sh` — never use raw `nohup` in the Bash tool
- **Remote commands (SSH)**: Use `nohup cmd & disown` pattern with absolute paths
- **One command per bg.sh call** — for multiple commands, use `bash -c '...'` as the command
- **Log path first, command after** — `bg.sh <log> <cmd...>`
- **Timeout: 15000ms** is enough for bg.sh (it only waits 3s internally)
- If bg.sh reports the process died, read the log for the error before retrying
