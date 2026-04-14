---
name: split-monolith-files
description: Split monolithic files into smaller modules to prevent context window bloat. Use when files exceed 8000 tokens (MONOLITH_TOKEN_THRESHOLD) or 800 lines (MONOLITH_LINE_THRESHOLD), refactoring large modules, organizing codebase structure, or when context window is being consumed too quickly by large files. Guard setup is handled by the install-upgrade sub-skill. Triggers on "split this file", "break down large file", "refactor monolith", "organize large module", or when files exceed manageable size thresholds.
---

# Split Monolith Files

Split large files into smaller, manageable modules to prevent context window bloat and improve code organization.

## When to Use This Skill

**Thresholds (either triggers):**
- More than 8000 tokens (default `MONOLITH_TOKEN_THRESHOLD`, measured by `tokuin`)
- More than 800 lines (default `MONOLITH_LINE_THRESHOLD`, measured by `wc -l`)
- Contains more than 20 functions/classes
- Causes noticeable context window consumption

**Exceptions (Do NOT split):**
- Auto-generated code (protobuf, bindings)
- Third-party vendor files
- Large configuration tables that serve single purpose
- Stable legacy core files where risk exceeds benefit
- Files listed in project's monolith guard exclude list

## Agent Routing

**The target file exceeds 8000 tokens by definition. Follow task delegation rules strictly.**

| Phase | Executor | Role |
|-------|----------|------|
| Phase 0: Guard setup | Main agent | Check exists → if missing, invoke `install-upgrade` sub-skill |
| Phase 1: Analyze | `csa run` (read-only) | Analyze structure, produce split plan. **Never modifies files.** |
| Phase 2: Prepare | Main agent | Git operations, branch creation |
| Phase 3: Split + Commit | Claude sub-agent | Move code, run `just pre-commit`, use `/commit` skill. Full cycle per unit. |
| Phase 4: Finalize | Main agent | Update barrel file, final `/commit` |

**CRITICAL rules:**
- `csa run` is **read-only advisor**. It analyzes files and returns a plan. It **NEVER** modifies files.
- All file modifications MUST go through Claude sub-agents (or CSA) which have Edit/Write tools.
- Do NOT read the monolith file into main agent context. Delegate reading to `csa run` using `@file_path` syntax.

## Core Workflow

### Phase 0: Setup Monolith Guard

**Before splitting, ensure the project has guard infrastructure to prevent future monolith commits.**

```bash
just -l 2>/dev/null | grep -q find-monolith-files
```

- If exists → skip to Phase 1
- If missing → run `/split-monolith-files:install-upgrade` to install the guard recipe

### Phase 1: Analyze

**Executor: `csa run`** — Do NOT read the target file in main agent.

Delegate analysis to CSA backend (large context window can handle any monolith file):

```
csa run prompt="@<file_path> Analyze this file for splitting into smaller modules.
Report:
1. Total token count and line count
2. All top-level items (functions, structs, classes, traits, impls) with line ranges
3. Logical groupings by domain/responsibility
4. Dependency graph between items (what calls/uses what)
5. Recommended split plan: which items go to which new file
6. Suggested new file names and directory structure"
```

Also run the lightweight script for quick metrics (does NOT load file into context):

```bash
python3 llm/coding/skills/split-monolith-files/scripts/analyze_file.py <file_path> --threshold 500
```

Read references for detailed guidance:
- [Split Strategies](references/split-strategies.md) - When and how to split
- [File Type Guide](references/file-type-guide.md) - Language-specific patterns
- [Checklist](references/checklist.md) - Pre-split and post-split verification

### Phase 2: Prepare

**Goal: Establish a known-good baseline before any splitting begins.**

1. **Ensure clean state:**
   ```bash
   git status  # Should be clean
   git checkout -b split/<filename>
   ```

2. **Verify tests pass:**
   ```bash
   just pre-commit
   ```
   This creates the **baseline commit** — the foundation for Phase 3's atomic commit strategy.

3. **Commit the baseline** (if pre-commit made any auto-fixes):
   ```bash
   /commit  # or manual: git commit -m "chore: establish baseline for splitting"
   ```

**Why baseline matters for atomic commits:**
- Phase 3's rollback strategy (`git reset --hard HEAD~1`) depends on having a working state to return to
- If baseline is broken, all subsequent atomic commits build on quicksand
- First atomic commit in Phase 3 can use `HEAD~1` to refer back to this known-good state

### Phase 3: Incremental Split + Commit

**Executor: Claude sub-agent** — handles the full cycle: move code, test, commit.

**CRITICAL: One logical unit per commit. Each commit MUST pass pre-commit.**

```
Loop (main agent coordinates):
  1. From Phase 1 split plan, pick the next logical unit to extract
  2. Claude sub-agent (single call per unit):
     a. Move code to new file, update imports/exports
     b. Run `just pre-commit`
     c. If pass → /commit (message: `refactor: extract <what> from <original-file>`)
     d. If fail → fix or rollback (`git reset --hard`)
  3. Main agent checks sub-agent result, picks next unit
```

#### Atomic Commit Strategy (CRITICAL)

**Every successful extraction is one atomic commit. Never batch multiple extractions.**

| Commit | State | Recovery |
|--------|-------|----------|
| Initial | Baseline working state | `git reset --hard HEAD~N` to return |
| After 1st extract | First unit split, tests pass | `git reset --hard HEAD` abandons current attempt |
| After 2nd extract | Two units split, tests pass | `git stash && git reset --hard HEAD~1` back to 1 unit |
| ... | ... | Always recoverable to last passing state |

**Why atomic commits matter:**
- **Failure recovery**: If extraction N fails, `git reset --hard HEAD~1` returns to last working state (after extraction N-1)
- **Bisect safety**: Each commit is a valid state for `git bisect`
- **Review clarity**: Each commit shows one logical change
- **CI/CD compatible**: Every commit could theoretically be deployed

**Recovery commands:**
```bash
# Current extraction failed, return to last good commit:
git reset --hard HEAD~1

# Multiple failures, return to baseline (before any splits):
git reset --hard origin/main  # or the branch point

# Save current (broken) work before resetting:
git stash push -m "failed-attempt: <what-was-being-done>"
git reset --hard HEAD~1
```

**Why sub-agent handles full cycle?**
- Main agent context stays minimal (no test output, no git diff)
- Each move+test+commit is self-contained
- Sub-agent has Edit/Write/Bash/Skill tools for the complete workflow

**Why one unit per call?**
- Atomic commits ensure always have a working state to return to
- Partial progress is preserved even if session ends early
- Eliminates risk of "partial batch" leaving repo in broken state

### Phase 4: Finalize

1. **Update barrel file** (index.ts, mod.rs, lib.rs) to re-export from new modules
2. **Final `/commit`**

## Scripts

### analyze_file.py

Quick structural metrics without loading file into context:

```bash
python3 llm/coding/skills/split-monolith-files/scripts/analyze_file.py <file_path> --threshold 500
```
