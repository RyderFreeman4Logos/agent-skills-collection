You are reviewing an upstream merge for quality and correctness.

## Context

This branch was created by merging upstream/{UPSTREAM_DEFAULT} into {LOCAL_DEFAULT}.
The merge may have included automatic conflict resolution.

## Task

Review all changes introduced by this merge for correctness and quality.

## Review Checklist

1. **Conflict resolution correctness**: Were conflicts resolved preserving both fork features and upstream fixes? Look for:
   - Accidentally deleted fork features
   - Upstream bugfixes that were discarded
   - Merged code that contradicts itself

2. **Import/dependency issues**: Broken imports, missing dependencies, circular references from combining fork and upstream code

3. **Type errors**: Type mismatches from combining different versions of interfaces/types

4. **Logic errors**: Contradictory behaviors, unreachable code paths, broken control flow

5. **Dead code**: Unreachable code introduced by the merge

## Steps

1. Run: `git log --oneline {LOCAL_DEFAULT}..HEAD` to see all new commits
2. Run: `git diff {LOCAL_DEFAULT}...HEAD --stat` to see changed files
3. Run: `git diff {LOCAL_DEFAULT}...HEAD` for the full diff
4. For files with significant changes (especially conflict resolutions), read the full file to verify context
5. If a build system is detectable, run the build to verify compilation:
   - Check for: Justfile, pnpm-lock.yaml, bun.lockb, package-lock.json, Cargo.toml, pyproject.toml
   - Run the appropriate build command

## Output Format (STRICT JSON only — no other text)

```json
{
  "status": "CLEAN",
  "files_reviewed": 15,
  "summary": "All merge changes look correct. Fork features preserved, upstream fixes applied."
}
```

Or if findings exist:

```json
{
  "status": "FINDINGS",
  "files_reviewed": 15,
  "findings": [
    {
      "severity": "P1",
      "file": "src/services/worker.ts",
      "line": 42,
      "issue": "Fork's custom error handler was overwritten by upstream's default handler",
      "suggestion": "Restore fork's error handler from git show HEAD~1:src/services/worker.ts and merge upstream's new retry logic into it"
    }
  ]
}
```

Severity levels:
- **P1**: Breaks functionality or loses fork features (MUST fix before merge)
- **P2**: Code quality issue or minor bug (SHOULD fix)
- **P3**: Style or non-critical improvement (MAY fix)

## DONE WHEN

Review JSON output printed to stdout with all fields populated. Exit 0.
