You are performing an upstream merge for a fork repository.

## Context

Read the recon data from /tmp/upstream-sync-recon.json to understand the divergence.

## Task

Merge upstream/{UPSTREAM_DEFAULT} into the current branch (which is based on {LOCAL_DEFAULT}).

## Steps

1. Run: `git merge upstream/{UPSTREAM_DEFAULT}`
2. If merge completes cleanly (no conflicts) → report success and exit
3. If conflicts exist:
   a. Run: `git diff --name-only --diff-filter=U` to list conflicting files
   b. Read the recon JSON to get fork_features[].files for identifying fork-specific paths
   c. For EACH conflicting file:
      - Read all three versions:
        - Base: `git show :1:<file>`
        - Ours (fork): `git show :2:<file>`
        - Theirs (upstream): `git show :3:<file>`
      - Determine resolution strategy:
        - If file is in fork_features files list → prioritize OUR changes, incorporate upstream changes that don't conflict with fork intent
        - If upstream commit message for this file contains "fix", "security", "vulnerability", "CVE", "patch" → prioritize THEIR changes, preserve fork additions if compatible
        - If both sides have meaningful non-overlapping changes → three-way merge: start from base, apply both sets of changes
        - If both sides changed the SAME lines with different intent → preserve both functionalities, refactor if needed to make both work
      - Write the resolved content to the file (overwrite the conflict markers)
      - Run: `git add <file>`
   d. After all conflicts resolved: `git commit --no-edit`

## Constraints

- NEVER delete fork-specific code just to resolve a conflict
- NEVER comment out code to avoid conflicts
- NEVER add @ts-ignore, #[allow(...)], or equivalent suppressions
- NEVER change function signatures unless both sides changed them (verify all call sites if you do)
- If a conflict is genuinely too complex (e.g., both sides restructured the same module completely), STOP and report it as unresolvable rather than producing a broken merge

## Output Format (STRICT JSON only — no other text before or after)

On success:
```json
{"status": "success", "conflicts_resolved": 0, "files_resolved": [], "clean_merge": true}
```

On success with conflicts resolved:
```json
{"status": "success", "conflicts_resolved": 3, "files_resolved": ["path/a.ts", "path/b.ts", "path/c.ts"], "clean_merge": false, "resolution_notes": [{"file": "path/a.ts", "strategy": "ours-priority", "reason": "fork feature file"}]}
```

On unresolvable conflict (DO NOT commit, DO NOT abort — leave merge state for caller):
```json
{"status": "unresolvable", "resolved": ["path/a.ts"], "unresolvable": [{"file": "path/b.ts", "reason": "both sides restructured module completely"}]}
```

## DONE WHEN

Either: merge commit exists on current branch with all conflicts resolved (status=success), or unresolvable conflicts are reported with clear details (status=unresolvable). Exit 0 in both cases.
