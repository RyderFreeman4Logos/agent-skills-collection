---
name: upstream-sync
description: Synchronize fork repository with upstream. Handles conflict resolution, quality gates, and submodule recursion via CSA delegation. Trigger on "sync upstream", "merge upstream", "同步 upstream", "拉取上游".
---

# Upstream Sync

Orchestrate fork-to-upstream synchronization with intelligent conflict resolution, full quality pipeline, and recursive submodule support.

## When to Use

User says: "sync upstream" / "merge upstream" / "upstream sync" / "同步 upstream" / "拉取上游"

## Architecture

- **You (main agent)** = orchestrator. Route decisions, review CSA output, talk to user.
- **CSA sub-agents** = executors. Heavy lifting: recon, merge, review.
- **Rule**: Keep main agent context CLEAN. Never read large diffs yourself — delegate to CSA.
- **Prompt templates**: `~/.claude/skills/upstream-sync/prompts/` — read and fill variables before passing to CSA.

## CSA Invocation Notes

All `csa` commands MUST include `--sa-mode false` (required for root callers). Prefer explicit tool selection:

```bash
csa run --sa-mode false --tool claude-code "<prompt>"
csa review --sa-mode false --tool claude-code --diff
```

CSA output contains `[thought]` logs mixed with actual output. When extracting JSON from CSA stdout, use robust parsing (search for `{"upstream_ahead"` or similar anchor, then extract the JSON object).

## Variables

Detect these during Phase 0 and use throughout:

| Variable | Description | Detected In |
|----------|-------------|-------------|
| `UPSTREAM_DEFAULT` | Upstream's default branch (main/master/etc) | Phase 0.3 |
| `LOCAL_DEFAULT` | Origin's default branch | Phase 0.4 |
| `UPSTREAM_URL` | Upstream remote URL | Phase 0.2 |
| `BRANCH` | Feature branch name for this sync | Phase 2.1 |

---

## Phase 0: Pre-flight Checks

Run ALL checks before any other phase. ALL must pass.

### 0.1 Dirty Tree Check

```bash
git status --porcelain
```

- Empty → PASS
- Non-empty → **STOP**. Tell user: "工作目录不干净，请先 `git stash` 或 `git commit`"

### 0.2 Upstream Remote Check

```bash
git remote -v
```

- Has `upstream` → PASS, extract URL as `UPSTREAM_URL`
- No `upstream` → **STOP**. Tell user: "未找到 `upstream` remote，请先添加：`git remote add upstream <url>`"

### 0.3 Fetch Upstream (MUST happen before branch detection)

```bash
git fetch upstream
```

If fetch fails → **STOP**, report network/auth error.

### 0.4 Default Branch Detection

```bash
# Upstream default branch
UPSTREAM_DEFAULT=$(git symbolic-ref refs/remotes/upstream/HEAD 2>/dev/null | sed 's|refs/remotes/upstream/||')
if [ -z "$UPSTREAM_DEFAULT" ]; then
  UPSTREAM_DEFAULT=$(git remote show upstream 2>/dev/null | grep 'HEAD branch' | awk '{print $NF}')
fi
: ${UPSTREAM_DEFAULT:=main}

# Local default branch
LOCAL_DEFAULT=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's|refs/remotes/origin/||')
: ${LOCAL_DEFAULT:=main}
```

### 0.5 Report to User

```
✅ Pre-flight 通过
- 工作目录: clean
- Upstream remote: {UPSTREAM_URL}
- Upstream 默认分支: {UPSTREAM_DEFAULT}
- 本地默认分支: {LOCAL_DEFAULT}
```

---

## Phase 1: Reconnaissance (CSA)

### 1.1 Execute Recon

Read the prompt template at `~/.claude/skills/upstream-sync/prompts/recon.md`.

Replace `{LOCAL_DEFAULT}` and `{UPSTREAM_DEFAULT}` with detected values.

Execute via CSA as **foreground Bash** (critical-path, per AGENTS.md rule 026):

```bash
csa run --tool auto "<filled recon prompt>"
```

**IMPORTANT**: Capture CSA stdout. The output is JSON. Save it to a temporary file for Phase 2:

```bash
csa run --tool auto "<prompt>" | tee /tmp/upstream-sync-recon.json
```

If `csa run` is not available or fails, you can use the Claude Code `Agent` tool (subagent_type=general-purpose) as fallback — but only with user's explicit permission per AGENTS.md rule 004.

### 1.2 Parse and Gate

Parse the JSON output:

- `upstream_ahead == 0` → Tell user "✅ 已是最新，无需同步" → **STOP**
- `upstream_ahead > 0` → Report to user:

```
📊 侦察结果:
- Upstream 领先: {upstream_ahead} 个 commit
- Fork 领先: {fork_ahead} 个 commit
- 潜在冲突文件: {conflict_candidates count} 个
  {list conflict files}

继续 merge？(Y/n)
```

Wait for user confirmation before Phase 2.

### 1.3 CSA Unavailable

If CSA returns quota/cooldown error → **STOP and ask user** per AGENTS.md rule 004:
1. 等待 cooldown
2. 换 CSA tool: `csa run --tool <other-tool> ...`
3. 授权主 agent 接管（用户必须明确同意降级）

---

## Phase 2: Merge (CSA)

### 2.1 Create Feature Branch

```bash
BRANCH="sync/upstream-$(date +%Y-%m-%d-%H%M)"
if git show-ref --verify --quiet "refs/heads/$BRANCH"; then
  N=2
  while git show-ref --verify --quiet "refs/heads/$BRANCH-$N"; do N=$((N+1)); done
  BRANCH="$BRANCH-$N"
fi
git checkout -b "$BRANCH" "$LOCAL_DEFAULT"
```

### 2.2 Execute Merge via CSA

Read the prompt template at `~/.claude/skills/upstream-sync/prompts/merge.md`.

Replace variables: `{LOCAL_DEFAULT}`, `{UPSTREAM_DEFAULT}`.

For the recon data, pass the file path (NOT inline JSON — avoids shell escaping issues):

```bash
csa run --tool auto "Read the recon data from /tmp/upstream-sync-recon.json first, then: <filled merge prompt>"
```

**IMPORTANT**: Foreground Bash with `timeout:600000`.

### 2.3 Handle Results

- **Clean merge or conflicts resolved** (CSA reports success):
  - Main agent verifies: `grep -rn '<<<<<<< \|======= \|>>>>>>> ' . --include='*.ts' --include='*.js' --include='*.rs' --include='*.py' --include='*.go' || echo "CLEAN"`
  - If conflict markers found → CSA resolution incomplete, abort and report
  - If clean → Phase 3

- **CSA cannot resolve** (reports unresolvable):
  ```bash
  git merge --abort
  git checkout "$LOCAL_DEFAULT"
  ```
  Report unresolvable files + reasons to user.

- **CSA unavailable mid-merge**:
  ```bash
  git merge --abort
  git checkout "$LOCAL_DEFAULT"
  ```
  STOP per AGENTS.md rule 004.

---

## Phase 3: Quality Gates

### 3.1 Auto-detect Build System

Check in order (first match wins):

| Check File | Build Command | Test Command |
|------------|--------------|--------------|
| `Justfile` | `just build` or `just pre-commit` | `just test` |
| `pnpm-lock.yaml` | `pnpm run build` | `pnpm test` |
| `bun.lockb` | `bun run build` | `bun test` |
| `package-lock.json` | `npm run build` | `npm test` |
| `yarn.lock` | `yarn build` | `yarn test` |
| `Cargo.toml` | `cargo build` | `cargo test` |
| `pyproject.toml` | `uv run python -m build` | `uv run pytest` |
| None found | Ask user | Ask user |

### 3.2 Build (Main Agent, Foreground Bash)

Run build command. If it fails:
1. Delegate fix to CSA: `csa run --tool auto "Fix this build error in {cwd}: {error_output}"`
2. Main agent reviews CSA fix — watch for red flags:
   - Deleting code to silence errors
   - Commenting out problematic sections
   - Adding `@ts-ignore` / `#[allow(...)]`
3. If fix looks good → re-run build
4. **Max 2 rounds**. If still failing → report to user, offer cleanup:
   ```bash
   git checkout "$LOCAL_DEFAULT"
   git branch -D "$BRANCH"
   ```

### 3.3 Test (Main Agent, Foreground Bash)

Same 2-round pattern as 3.2.

### 3.4 CSA Review

```bash
csa review --diff
```

- CLEAN → Phase 4
- Findings:
  1. CSA attempts fix: `csa run --tool auto "Fix these review findings: {findings}"`
  2. Main agent reviews fix
  3. Re-run build + test after fix
  4. Max 2 rounds → report to user

---

## Phase 4: Delivery

### 4.1 Commit Fixes (if any from Phase 3)

```bash
git add -A
git commit -m "fix: resolve quality issues from upstream merge"
```

Skip if no changes since merge commit.

### 4.2 Push

```bash
git push origin "$BRANCH" --force-with-lease
```

NEVER use `--force`. If push fails, report to user.

### 4.3 Create PR

```bash
gh pr create --base "$LOCAL_DEFAULT" \
  --title "sync: merge upstream/$UPSTREAM_DEFAULT ($(date +%Y-%m-%d))" \
  --body "## Summary
- Synced with upstream/$UPSTREAM_DEFAULT
- Upstream commits merged: {upstream_ahead}
- Conflict files resolved: {conflict_count}

## Quality Gates
- [x] Build passed
- [x] Tests passed
- [x] CSA review clean

Generated with upstream-sync skill"
```

Replace `{upstream_ahead}` and `{conflict_count}` with actual values from Phase 1/2 output.

**NEVER create PR to upstream.** Always `--base` targets the local default branch on origin.

### 4.4 PR Review (Optional)

If the `pr-codex-bot` skill is available (check via skill list), invoke it:
- `/pr-codex-bot` — follows its own workflow (local review + cloud bot + fallback)

If not available, the CSA review from Phase 3.4 serves as the review.

If codex-bot rejects: follow pr-codex-bot's fallback protocol (local `csa review --branch` as authoritative review).

### 4.5 Report and Wait

```
✅ PR 已创建: {PR_URL}
请审查后决定是否合并。

输入"合并"/"merge" 来合并 PR。
或在 GitHub 上手动操作。
```

**Do NOT auto-merge** unless user explicitly says "自动合并" / "auto merge".

---

## Phase 5: Submodule Recursion (Max Depth: 1)

### 5.1 Detect Fork Submodules

```bash
git submodule foreach --quiet 'echo $sm_path'
```

For each submodule path, check for `upstream` remote:
```bash
git -C "$sm_path" remote -v | grep -w upstream
```

Only process submodules with an `upstream` remote.

If no fork submodules found → skip Phase 5.

### 5.2 Execute Per Submodule

For each fork submodule:
1. Report: "正在同步子模块: {sm_path}"
2. `cd` into submodule
3. Execute Phase 0 through Phase 4 (NOT Phase 5 — no nested recursion)
4. `cd` back to main repo
5. Record result: success/failure + details

**Each submodule is independent** — one failure does NOT block others.

### 5.3 Commit Submodule Pointer Updates

After all submodules processed, if any were updated:

```bash
git add <updated submodule paths>
git commit -m "chore: update submodule pointers after upstream sync"
git push origin "$BRANCH" --force-with-lease
```

### 5.4 Final Report

```
📋 Upstream Sync 完成报告:

主仓库:
- 状态: ✅ 成功 / ❌ 失败
- PR: {url}
- Upstream commits: {count}
- 冲突解决: {count} 个文件

子模块:
- {sm_path_1}: ✅ / ❌ {details}
- {sm_path_2}: ✅ / ❌ {details}
```
