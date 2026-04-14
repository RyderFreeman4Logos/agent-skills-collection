---
name: split-monolith-files:install-upgrade
description: Install or upgrade the find-monolith-files justfile recipe. Dual-threshold guard (token + line count) with submodule support. Use when a project lacks monolith detection or needs upgrading.
allowed-tools: Read, Edit, Write, Bash, Grep, Glob
---

# Install/Upgrade Monolith Guard

Install or upgrade the `find-monolith-files` justfile recipe that prevents monolith files from being committed.

## When to Use

- Project does not have `find-monolith-files` in justfile yet
- Upgrading an existing recipe (e.g., adding line count threshold, submodule support)
- Setting up a new project with monolith prevention

## Prerequisites

| Tool | Purpose | Required |
|------|---------|----------|
| `just` | Task runner | Yes |
| `tokuin` | Token counter | Yes (fallback: line-only mode) |
| `parallel` | Concurrent file checking | Yes |
| `jq` | JSON processing | Yes |

## Installation Steps

### Step 1: Check for existing guard

```bash
just -l 2>/dev/null | grep -q find-monolith-files
```

- If missing → proceed to Step 2
- If exists and upgrading → read existing recipe first to preserve project-specific excludes

### Step 2: Read project context

1. Read [Monolith Guard Excludes](references/monolith-guard-excludes.md) for common exclude patterns
2. Read the project's justfile to understand its structure
3. If upgrading: preserve existing project-specific exclude patterns

### Step 3: Add/update `find-monolith-files` recipe

Add to the project's justfile, customizing the exclude list per project (each pattern with a comment):

```just
# Detect monolith files by token/line count using tokuin + parallel
# Fails fast on first file exceeding threshold; blocks commit
# Env: MONOLITH_TOKEN_THRESHOLD (default 8000), MONOLITH_LINE_THRESHOLD (default 800), TOKUIN_MODEL (default gpt-4)
find-monolith-files:
    #!/usr/bin/env bash
    set -euo pipefail
    THRESHOLD_TOKENS="${MONOLITH_TOKEN_THRESHOLD:-8000}"
    THRESHOLD_LINES="${MONOLITH_LINE_THRESHOLD:-800}"
    MODEL="${TOKUIN_MODEL:-gpt-4}"

    _monolith_error() {
        local file="$1" actual="$2" limit="$3"
        echo ""
        echo "=========================================="
        echo "ERROR: Monolith file detected! ($actual, limit: $limit)"
        echo "  File: $file"
        echo "=========================================="
        echo ""
        echo "REQUIRED ACTION:"
        echo "1. Stash your current work first:  git stash push -m 'pre-split'"
        echo "2. Split this file:                /split-monolith-files"
        echo "3. After splitting, retry your commit."
        echo ""
        echo "WHY: Large files cause context window bloat and degrade LLM performance."
        echo "IMPORTANT: Stash before splitting so you can recover via 'git stash pop' if splitting fails."
        echo "=========================================="
    }

    check_file() {
        local file="$1"
        local threshold_tokens="$2"
        local threshold_lines="$3"
        local model="$4"
        # --- Explicit excludes (customize per project) ---
        case "$file" in
            *.lock|*lock.json|*lock.yaml) return 0 ;;  # package manager locks
            *.min.*) return 0 ;;                         # minified assets
            */AGENTS.md|*/FACTORY.md) return 0 ;;        # auto-generated rule aggregation
            # Add project-specific excludes here with comments
        esac
        [ -f "$file" ] || return 0
        grep -Iq '' "$file" 2>/dev/null || return 0  # skip binary files

        # Fast pre-filter: line count (zero-cost, no external tools)
        local lines
        lines=$(wc -l < "$file")
        if [ "$lines" -gt "$threshold_lines" ]; then
            _monolith_error "$file" "$lines lines" "$threshold_lines lines"
            return 1
        fi

        # Accurate check: token count (requires tokuin)
        local tokens
        tokens=$(tokuin estimate --model "$model" --format json "$file" 2>/dev/null \
            | jq -r '.tokens // 0')
        if [ "$tokens" -gt "$threshold_tokens" ]; then
            _monolith_error "$file" "$tokens tokens" "$threshold_tokens tokens"
            return 1
        fi
        return 0
    }
    export -f check_file _monolith_error

    git ls-files --recurse-submodules \
        | parallel --halt now,fail=1 check_file {} "$THRESHOLD_TOKENS" "$THRESHOLD_LINES" "$MODEL"
```

### Step 4: Add to pre-commit pipeline

Add `find-monolith-files` as the **first** dependency of the `pre-commit` recipe:

```just
# Before:
pre-commit: check-chinese fmt lint test build-dioxus

# After:
pre-commit: find-monolith-files check-chinese fmt lint test build-dioxus
```

First position ensures monolith detection runs before expensive checks (fail early).

### Step 5: Verify

```bash
just find-monolith-files
```

If no monolith files exist, the command exits silently with code 0.

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| Dual threshold (token + line) | Token = LLM context cost; line = human maintainability. Either triggers guard. |
| Line check before token check | `wc -l` is instant; skips tokuin for already-caught files |
| `--recurse-submodules` | Prevents false negatives in monorepo + submodule setups |
| `parallel --halt now,fail=1` | Stops all jobs on first failure; fast feedback |
| Error message = prompt | Claude Code reads hook failure as instruction to split |
| `case` statement excludes | Explicit, commented, per-project customizable |
| Environment variable thresholds | Default 8000 tokens / 800 lines; override without editing justfile |
| `_monolith_error` helper | DRY: single error format for both token and line violations |

## Upgrade Checklist

When upgrading an existing `find-monolith-files` recipe:

1. [ ] Preserve project-specific `case` excludes
2. [ ] Add `THRESHOLD_LINES` if missing (line count guard)
3. [ ] Change `git ls-files` to `git ls-files --recurse-submodules` if monorepo
4. [ ] Add `_monolith_error` helper if using old inline echo format
5. [ ] Verify: `just find-monolith-files` passes
