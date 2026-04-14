---
name: kv-keepalive
description: Schedule periodic self-wake-ups via ScheduleWakeup to keep Opus 1h KV cache warm while waiting on a long-running background task (Claude Code subagent, CSA session, CI run, external process). Use proactively when a dispatched task is expected to take >30min and the main agent would otherwise idle past the 1h Opus KV TTL.
user-invocable: true
---

# kv-keepalive

Keep Opus 1M-context KV cache alive across long background waits with self-scheduled wake-up ticks.

## Problem

Opus 1M context uses an **extended KV cache with ~1h TTL** (verified 2026-04-10 on `claude-opus-4-6[1m]`). Pure idle for >1h expires the cache — the next turn reloads full context at large one-time token cost. The standard "5-min prompt cache TTL" number does NOT apply to the 1M-context Opus cache.

Failure mode without this skill:
1. Main agent dispatches 60-min bg task (subagent / `csa run` / CI watch)
2. Main agent says "保持 idle 最省成本" and stops working
3. Task runs 70 min; TTL expires at 60 min
4. Completion notification arrives → main agent re-prompts → full reload
5. Large re-prompt cost that was 100% avoidable with one `ScheduleWakeup` call

## Solution

Immediately after dispatching a bg task with expected duration >30 min, fire:

```
ScheduleWakeup(
  delaySeconds=2700,
  reason="refresh KV; peek <task description>",
  prompt="<<autonomous-loop-dynamic>>"
)
```

- `2700s` = 45 min, safely below 1 h TTL with >10 min margin.
- `<<autonomous-loop-dynamic>>` is the literal sentinel that tells the runtime to resolve to autonomous-loop instructions at fire time — works outside an explicit `/loop` invocation (verified).
- `reason` becomes telemetry + user-visible — be specific ("peek subagent abc123 + PR 750 CI"), not generic ("check stuff").

When the wake fires:

1. Probe the bg task's current state (see checklist below).
2. If still running → `ScheduleWakeup(2700s)` again.
3. If completed → break the tick loop and resume normal flow with the task's result.

## When to use

- Claude Code native subagent dispatched with `Agent(run_in_background=true)` and expected duration >30 min
- CSA session started via `csa run` that you're waiting on with `csa session wait`
- GitHub CI on a PR you just pushed, expected to take >30 min
- Any external long-running process you want to idle on but cannot afford to let the Opus 1M cache expire

## When NOT to use

- Expected duration <30 min — completion notification will fire first; scheduling a tick wastes a turn
- Non-Opus / non-1M-context model — standard 5-min TTL means the tick math (2700s) is already 9× past expiry and doesn't help
- Already inside `/loop` with an explicit interval (`/loop 45m ...`) — `/loop` drives wake-ups itself; stacking `ScheduleWakeup` is redundant
- Short polls on something about to finish (<5 min to completion) — direct wait is simpler

## Timing rules

| Delay band | Use for | Rationale |
|------------|---------|-----------|
| 60–270 s | active polling near completion | under standard 5-min cache TTL, stays warm cheaply |
| **300 s (5 min)** | **NEVER** | dead zone — pays standard-cache miss without amortizing |
| 1200–1800 s | default ticks when no specific signal to watch | 20–30 min is the general autonomous-loop sweet spot |
| **2700 s (45 min)** | **default for this skill** | below 1 h Opus 1M TTL, leaves buffer for tick work |
| 3600 s | absolute ceiling | `ScheduleWakeup` runtime clamps `[60, 3600]` |

## Probe checklist (on wake)

Identify the bg task type, then pick the right probe:

- **Claude Code bg subagent**: the harness auto-notifies on completion. If no notification has arrived, the agent is still running. Do not re-read the output JSONL — it will overflow context. Just reschedule.
- **CSA session**: `csa session list --limit 5` and look for the target ULID's status column. If `Active`/`Available` → reschedule. If `Failed`/`Completed` → stop and handle the result at `~/.local/state/cli-sub-agent/<path>/sessions/<ULID>/result.toml`.
- **GitHub CI**: `gh pr view <N> --json mergeStateStatus,statusCheckRollup` — `mergeStateStatus == CLEAN` or all checks complete → stop. Otherwise reschedule.
- **External process** (systemd-run, nohup-launch, etc.): whatever probe the user set up (PID alive check, log-file mtime, etc.). If still alive → reschedule.

Keep each probe ≤2 Bash calls to minimize tick-turn cost.

## Design rationale

- **Autonomous sentinel over explicit /loop**: the autonomous-loop-dynamic sentinel means the user does not need to wrap everything in `/loop` manually. The skill composes with natural workflow.
- **Fixed 45 min default**: dynamic computation from `kv_cache.long_poll_seconds` was considered but adds config coupling. 45 min is safe for the documented 1 h Opus TTL; if Anthropic changes the TTL, update this skill, not every caller.
- **No auto-cancel on task completion**: the skill has no cancel primitive; relies on the on-wake probe to break the loop. Extra ticks after completion are harmless — each one is just a fast probe + exit.
- **AGENTS.md rule 031 alignment**: the 45-min tick is outside the "short poll ≤250s / long poll (kv_cache.long_poll_seconds) / ≥18000s" bands. That rule governs **synchronous sleep inside Bash** (which blocks the main agent and burns KV cache during the sleep). `ScheduleWakeup` is fundamentally different — it exits the turn entirely, so the "sleep band" rules do not apply.

## Example: dispatching a subagent with keepalive

```
1. Agent(run_in_background=true, prompt=...)
   → returns agentId=abc123

2. ScheduleWakeup(
     delaySeconds=2700,
     reason="refresh KV; peek subagent abc123 + PR 750 CI",
     prompt="<<autonomous-loop-dynamic>>"
   )
   → "Next wakeup scheduled for 22:51:00 (in 2753s)."

3. End turn. Main agent idles.

4. At 22:51, harness resumes conversation with autonomous-loop context.

5. Check for completion notification. None → Bash `gh pr view 750 --json statusCheckRollup`.
   Subagent still running, CI still pending.

6. ScheduleWakeup(2700s) again. End turn.

7. Eventually subagent notification arrives mid-idle. Main agent resumes with result;
   any pending wakeup tick just becomes a no-op probe when it fires.
```

## Example: waiting on a CSA session

```
1. csa run --sa-mode true --tier tier-4-critical --model-spec ... "prompt"
   → returns session ULID 01KP2G8E79X

2. Bash run_in_background=true:
   `csa session wait 01KP2G8E79X`

3. ScheduleWakeup(
     delaySeconds=2700,
     reason="refresh KV; peek csa session 01KP2G8E79X (tier-4-critical)",
     prompt="<<autonomous-loop-dynamic>>"
   )

4. End turn.
```

## Related

- `/loop` — user-facing interval-driven loop; composes but is not required
- `/schedule` — cron-scheduled remote agents; different use case (persistent schedules, not single-task keepalive)
- `/wd` — four-state monitor for **remote SSH** bg processes; not applicable to in-harness subagents or CSA sessions
- `MEMORY.md` `project_kv_cache_ttl_1h_opus` — the ground-truth verification of Opus 1M TTL
- AGENTS.md rule 031 (sleep-interval-bands), rule 032 (background-long-running) — govern synchronous sleep, not `ScheduleWakeup`
