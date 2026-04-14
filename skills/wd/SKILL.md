---
name: wd
description: Monitor a remote background process (via SSH) with four-state exit (success/fail/alive/timeout). Exits periodically to keep main agent KV cache warm. Always runs locally.
---

# Watchdog Skill

Monitor a remote (or local) background process and get notified when it completes, fails, or needs a check-in.

## Core Principle

**Watchdog MUST run on the local machine** (`run_in_background: true`), never on the remote host.
This guarantees the harness delivers a notification regardless of exit reason — SSH drops, process crash, timeout, or clean completion.

**Watchdog MUST exit periodically** to keep the main agent's KV cache warm. A background task that runs silently for hours provides no notifications — the main agent's KV cache goes cold (TTL ~1 hour). The watchdog exits at each CHECKIN interval, main agent processes the notification (warms KV cache), then relaunches.

## Four-State Exit

Every watchdog has exactly four possible outcomes:

| State | Condition | Exit | Action |
|-------|-----------|------|--------|
| **SUCCESS** | Process exited + log contains success marker | 0 | Print result |
| **FAIL** | Process exited + no success marker | 1 | Print last N lines of log |
| **ALIVE** | CHECKIN reached + process still running | 0 | Print progress (tail of log) |
| **TIMEOUT** | DEADLINE reached + process still running | 1 | Kill process, print last N lines |

**ALIVE is the normal exit for long-running tasks.** Main agent relaunches the watchdog after each ALIVE exit.

## Parameters

| Parameter | Description | Example |
|-----------|-------------|---------|
| `HOST` | SSH target (omit for local process) | `obj@gb10` |
| `PID` | Process ID to monitor | `3457906` |
| `LOG` | Absolute path to the process log file | `/home/obj/.../install.log` |
| `SUCCESS_MARKER` | Grep pattern indicating success | `Done\.\|SUCCESS\|completed` |
| `CHECKIN` | Seconds before reporting progress and exiting (**must be < KV cache TTL**) | `3000` (= 50 min) |
| `DEADLINE` | Absolute kill deadline in seconds (0 = no deadline, main agent manages) | `21600` (= 6 hr) |
| `INTERVAL` | Seconds between liveness checks within one cycle | `60` |

## Template — Remote Process (SSH)

```bash
# Watchdog: <description>
HOST="obj@gb10"
LOG="<absolute log path>"
PID=<pid>
SUCCESS_MARKER="Done"
CHECKIN=3000
DEADLINE=0
INTERVAL=60
ELAPSED=0

while true; do
  if ! ssh $HOST "kill -0 $PID 2>/dev/null"; then
    if ssh $HOST "tail -5 '$LOG'" | grep -qE "$SUCCESS_MARKER"; then
      echo "SUCCESS — <description>"
      ssh $HOST "tail -10 '$LOG'"
    else
      echo "FAIL — process exited without success marker. Last 20 lines:"
      ssh $HOST "tail -20 '$LOG'"
    fi
    exit 0
  fi

  if [ $DEADLINE -gt 0 ] && [ $ELAPSED -ge $DEADLINE ]; then
    echo "TIMEOUT — ${DEADLINE}s deadline reached, killing PID $PID"
    ssh $HOST "kill -TERM $PID 2>/dev/null"
    ssh $HOST "tail -20 '$LOG'"
    exit 1
  fi

  if [ $ELAPSED -ge $CHECKIN ]; then
    echo "ALIVE — process running after ${ELAPSED}s. Progress:"
    ssh $HOST "tail -10 '$LOG'"
    echo ""
    echo "=== RELAUNCH PROMPT (copy-paste context for main agent after compact) ==="
    echo "Watchdog check-in: <description> is still running."
    echo "  HOST=$HOST  PID=$PID  LOG=$LOG"
    echo "  SUCCESS_MARKER=$SUCCESS_MARKER"
    echo "Action: use /wd skill to relaunch watchdog with the same parameters above."
    echo "=== END RELAUNCH PROMPT ==="
    exit 0
  fi

  sleep $INTERVAL
  ELAPSED=$((ELAPSED + INTERVAL))
done
```

**Run with**: `run_in_background: true`

## Template — Local Process

```bash
# Watchdog: <description>
LOG="<absolute log path>"
PID=<pid>
SUCCESS_MARKER="Done"
CHECKIN=3000
DEADLINE=0
INTERVAL=60
ELAPSED=0

while true; do
  if ! kill -0 $PID 2>/dev/null; then
    if tail -5 "$LOG" | grep -qE "$SUCCESS_MARKER"; then
      echo "SUCCESS — <description>"
      tail -10 "$LOG"
    else
      echo "FAIL — process exited without success marker. Last 20 lines:"
      tail -20 "$LOG"
    fi
    exit 0
  fi

  if [ $DEADLINE -gt 0 ] && [ $ELAPSED -ge $DEADLINE ]; then
    echo "TIMEOUT — ${DEADLINE}s deadline reached, killing PID $PID"
    kill -TERM $PID 2>/dev/null
    tail -20 "$LOG"
    exit 1
  fi

  if [ $ELAPSED -ge $CHECKIN ]; then
    echo "ALIVE — process running after ${ELAPSED}s. Progress:"
    tail -10 "$LOG"
    echo ""
    echo "=== RELAUNCH PROMPT (copy-paste context for main agent after compact) ==="
    echo "Watchdog check-in: <description> is still running."
    echo "  PID=$PID  LOG=$LOG"
    echo "  SUCCESS_MARKER=$SUCCESS_MARKER"
    echo "Action: use /wd skill to relaunch watchdog with the same parameters above."
    echo "=== END RELAUNCH PROMPT ==="
    exit 0
  fi

  sleep $INTERVAL
  ELAPSED=$((ELAPSED + INTERVAL))
done
```

## KV Cache Warming Pattern

For tasks longer than the KV cache TTL (~1 hour), the watchdog and main agent form a relay:

```
Main agent → launch watchdog (CHECKIN=3000) → background
  ... 50 min pass ...
Watchdog exits ALIVE → notification → main agent processes (KV cache warmed)
Main agent → relaunch watchdog (same params) → background
  ... 50 min pass ...
Watchdog exits SUCCESS → notification → main agent reads results
```

Each ALIVE exit generates a notification, main agent generates tokens to process it, KV cache stays warm. **Without this pattern, a 4-hour background task means 3+ hours of cold KV cache.**

The main agent tracks cumulative launches. To enforce an absolute deadline across relaunches, either:
- Set DEADLINE in the watchdog (tracked per-launch, so set to total remaining time)
- Or track in the main agent and stop relaunching + manually kill

## Choosing CHECKIN

**Default: `CHECKIN=3000` (50 min).** This is the correct value for virtually all hours-long tasks — long enough that each relaunch's tokens are amortized, short enough that the 1-hour KV cache TTL stays warm.

**DO NOT pick arbitrary values in between.** Anything between 240s and 3000s both wastes tokens (relaunch overhead) AND risks cache expiry if the exact TTL drifts. Pick one of these three bands:

| Phase | CHECKIN | When to use |
|-------|---------|-------------|
| Startup sanity check | 240 (4 min) | Just launched, want to confirm process didn't immediately crash. Use for the FIRST watchdog only. |
| **Steady state (default)** | **3000 (50 min)** | **Any hours-long task in normal progress. Use this unless you have a specific reason not to.** |
| Near completion | tune by ETA | Last ~10 min before expected finish — set CHECKIN slightly above ETA to catch SUCCESS in one fire. |

**Why these exact values:**
- `240s` stays well inside the 5-min default KV cache TTL and catches early crashes fast.
- `3000s` = 50 min stays safely inside the 1-hour extended KV cache TTL (20% buffer against drift).
- Mid-band values (e.g. 600s, 1200s, 1800s) cost more relaunches per hour with zero cache benefit, and if the KV TTL is shorter than you think, you burn the cache anyway — worst of both worlds.

Old (pre-2026-04-13) advice used 1200s for "20 min check-ins." **That advice is deprecated** — it generated ~3 relaunches per hour when 1 would suffice, and if KV TTL was 5 min at that time, it still missed the cache. Use 3000s.

## Choosing INTERVAL

| Context | INTERVAL | Rationale |
|---------|----------|-----------|
| Install / download | 30s | Frequent progress, fast exit detection |
| Benchmark / inference | 60s | Longer cycles, less SSH overhead |
| Build from source | 45s | Moderate cycle time |

## Anti-Patterns

- **Silent long-runner**: Watchdog running for hours without exiting — KV cache goes cold, defeats the purpose
- **Remote watchdog**: Running the watchdog on GB10 via nohup — SSH drop = lost notification
- **Infinite poll**: No CHECKIN and no DEADLINE → orphan watchdog if process hangs
- **Polling after exit**: Not checking process liveness first → reading stale logs
- **Kill on check-in**: Killing the process just because CHECKIN was reached — ALIVE means report + exit, not kill
- **Mid-band CHECKIN** (e.g. 600s/1200s/1800s): wastes relaunch tokens without protecting the 1-hour KV cache. Use 240s (startup), 3000s (steady state), or ETA-sized (near completion) — nothing in between.

## Integration with nohup-launch

Typical workflow:
1. **nohup-launch** starts the process on GB10 via `bg.sh` → get PID + LOG
2. **watchdog** monitors it locally via `run_in_background` → notification on ALIVE/SUCCESS/FAIL
3. Main agent continues other work; on ALIVE notification, relaunches watchdog
4. On SUCCESS/FAIL notification, main agent reads results and proceeds
