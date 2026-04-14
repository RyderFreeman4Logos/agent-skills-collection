You are performing upstream sync reconnaissance for a fork repository.

## Task

Analyze the divergence between the local fork and upstream repository.

## Steps

1. Run: `git fetch upstream` (ensure latest refs)
2. Compute merge base: `MERGE_BASE=$(git merge-base {LOCAL_DEFAULT} upstream/{UPSTREAM_DEFAULT})`
3. Count divergence:
   - `git rev-list --count {LOCAL_DEFAULT}..upstream/{UPSTREAM_DEFAULT}` → upstream_ahead
   - `git rev-list --count upstream/{UPSTREAM_DEFAULT}..{LOCAL_DEFAULT}` → fork_ahead
4. List fork-only commits: `git log --oneline upstream/{UPSTREAM_DEFAULT}..{LOCAL_DEFAULT}`
5. List upstream-only commits: `git log --oneline {LOCAL_DEFAULT}..upstream/{UPSTREAM_DEFAULT}`
6. Upstream changed files: `git diff --stat $MERGE_BASE..upstream/{UPSTREAM_DEFAULT}`
7. Fork changed files: `git diff --stat $MERGE_BASE..{LOCAL_DEFAULT}`
8. Identify conflict candidates: files that appear in BOTH step 6 AND step 7
9. For each fork-only commit, list the files it touched: `git show --stat --format="" <hash>`

## Output Format (STRICT JSON only — no other text)

```json
{
  "upstream_ahead": <number>,
  "fork_ahead": <number>,
  "merge_base": "<full commit hash>",
  "fork_features": [
    {"hash": "<short hash>", "message": "<first line of commit message>", "files": ["path/to/file"]}
  ],
  "upstream_changes": [
    {"hash": "<short hash>", "message": "<first line of commit message>", "files": ["path/to/file"]}
  ],
  "conflict_candidates": ["path/to/file1", "path/to/file2"],
  "upstream_default": "{UPSTREAM_DEFAULT}",
  "local_default": "{LOCAL_DEFAULT}"
}
```

## Constraints

- Output ONLY the JSON object — no commentary, no markdown fences, no explanation
- All file paths must be relative to repository root
- If any git command fails, report the error in a `"error"` field and exit

## DONE WHEN

JSON output is printed to stdout with all fields populated. Exit 0.
