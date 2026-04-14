---
name: claude-md-compact
description: Add content to CLAUDE.md compactly (detail → .agents/project-rules-ref/, one-liner → CLAUDE.md), or slim down existing verbose entries. Follows AGENTS.md pattern to prevent unbounded CLAUDE.md growth.
---

# claude-md-compact: CLAUDE.md Compaction Skill

## When to Use

- Adding a new rule/lesson/trap to CLAUDE.md
- CLAUDE.md is getting long and needs slimming
- User says "写进 CLAUDE.md" / "加到 CLAUDE.md" / "瘦身" / "compact CLAUDE.md"

## Architecture

```
CLAUDE.md (loaded EVERY session — keep small)
  └─ one-liner: "topic | summary. 详见 `.agents/project-rules-ref/category/name.md`."
        └─ .agents/project-rules-ref/  (symlink → drafts/project-rules-ref/)
              └─ category/name.md  (full detail, loaded on-demand)
```

**Why**: CLAUDE.md loads into every conversation turn. Each extra line = context tax paid by every token generated. AGENTS.md proves the pattern works: 50+ rules compressed to one-liners with detail files.

## Two Modes

### Mode 1: ADD (new content)

Triggered by: user wants to add a finding/rule/trap to CLAUDE.md.

**Steps**:
1. **Categorize**: Pick a category from existing dirs or create a new one:
   `asr/ gb10/ heretic/ llm-judge/ ops/ pipeline/ training/ vllm/`
2. **Write detail file FIRST**: `.agents/project-rules-ref/<category>/<name>.md`
   - Use descriptive kebab-case filename (e.g., `scheduler-200k-fix.md`)
   - English section header, Chinese body (matches project convention)
   - Include: context, root cause, fix, verification command, cross-references
3. **Add ONE compact line to CLAUDE.md** under the appropriate `##` section:
   - Format: `**Topic summary**: key takeaway. 详见 \`.agents/project-rules-ref/category/name.md\`.`
   - HARD LIMIT: ≤ 3 lines. If it takes more, the summary is too detailed.
4. **Commit detail file** in drafts repo (`cd drafts && git add && git commit`)

### Mode 2: SLIM (extract existing verbose content)

Triggered by: user asks to slim/compact CLAUDE.md, or it exceeds ~15KB.

**Steps**:
1. **Measure**: Run `tokuin estimate CLAUDE.md` (or alias `ttf CLAUDE.md`) to get current token count. Target: ≤ 8000 tokens. Use token count (not line count) as the authoritative metric — lines can be misleading for dense content.
2. **Scan** CLAUDE.md for entries that are >3 lines AND not in the "stays inline" category (see below)
3. **For each candidate**:
   a. Create `.agents/project-rules-ref/<category>/<name>.md` with the full content
   b. Replace the CLAUDE.md entry with a ≤3-line summary + path reference
   c. Verify the summary alone is enough to trigger correct behavior in common cases
4. **Commit** both CLAUDE.md changes and new detail files
5. **Report** what was extracted, with before/after token counts (`tokuin estimate CLAUDE.md`)

## What STAYS Inline (NEVER Extract)

These MUST remain in CLAUDE.md because they need every-session presence:

| Type | Example | Why |
|------|---------|-----|
| **Reactive prohibitions** (禁止/不要/MUST NOT/NEVER) | "禁止在 GB10 上直接编辑文件" | Fires exactly when agent is about to do the forbidden thing |
| **Short commands/paths** (<2 lines) | "SSH `ssh obj@gb10`", "drafts/ is a symlink to ..." | Agents invoke these every session |
| **Critical one-shot guards** | "swap = 死机", "禁止中国模型处理政治内容" | Safety-critical, must be in context always |
| **Entries already ≤ 3 lines** | Most current one-liners | Already compact |

**When in doubt, LEAVE INLINE** — over-extraction is worse than under-extraction.

## What Gets Extracted

| Type | Example |
|------|---------|
| Multi-paragraph explanations with commands | GB10 gpu-memory-utilization budget formula (currently ~30 lines) |
| Detailed debugging SOPs | vLLM hang diagnostic SOP (currently ~40 lines) |
| Long configuration examples | Ollama 运维 (currently ~15 lines) |
| Detailed trade-off analysis | GB10 bandwidth constraint calculations |
| Historical incident write-ups | cgroup 分裂账本 details |

## Detail File Format

```markdown
## <English Title>

<Chinese body with technical detail>

### Context / 背景
<Why this rule exists, incident that caused it>

### Rule / 规则
<The actual rule, commands, verification>

### Cross-references / 关联
- diary-NNN: <incident diary>
- CLAUDE.md: <which section references this>
- Related: <other detail files>
```

## Quality Gate

Before replacing an inline entry with a reference:

1. **Read the one-liner summary out loud** — does it convey the essential "don't do X" or "always do Y"?
2. **Imagine the agent is about to do the wrong thing** — will the one-liner summary alone stop it?
3. **If the answer is "maybe not"** — keep the critical guard inline, only extract the explanation/details

## Example Transformation

**Before** (14 lines in CLAUDE.md):
```
## vLLM hang 诊断顺序 (silent hang SOP)

看到 "vllm 收请求不响应 / GPU 0% util / CPU 仍活" 这类 silent hang, 第一件事是查 host 内存...
[10 more lines of detailed steps]
```

**After** (2 lines in CLAUDE.md + detail file):
```
## vLLM hang 诊断顺序

**silent hang 第一件事查 host 内存** (`free -g`), 不是 cgroup/docker 视图 (GB10 CUDA 分配 bypass cgroup). 完整 10 步 SOP 详见 `.agents/project-rules-ref/vllm/hang-diagnostic-sop.md`.
```

## Workflow Integration

- This skill is triggered BEFORE writing to CLAUDE.md, not after
- If the user says "写进 CLAUDE.md" and the content is >3 lines, this skill activates automatically
- The superpowers:claude-md-management skills should defer to this skill for this project's CLAUDE.md
