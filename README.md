# Agent Skills Collection

A curated collection of high-quality, plug-and-play Skills for AI Agents (like `openclaw`, `claude code`, `gemini-cli`, `antigravity`).

## Available Skills

* **[notebooklm](./skills/notebooklm/SKILL.md)**: 高级 NotebookLM 数据处理与上传流水线。解决超长文档的静默截断和上限问题。
* **[wd (Watchdog)](./skills/wd/SKILL.md)**: 远程后台进程监控工具，带四态退出与 Agent KV Cache 预热保持。
* **[claude-md-compact](./skills/claude-md-compact/SKILL.md)**: 智能管理与压缩 `CLAUDE.md`，防止上下文无限膨胀。
* **[nohup-launch](./skills/nohup-launch/SKILL.md)**: 后台持久化启动任务（免疫 Agent 会话死亡），适用于训练、推理等长耗时任务。
* **[upstream-sync](./skills/upstream-sync/SKILL.md)**: 自动化上游仓库 Fork 同步与冲突解决工作流。
* **[split-monolith-files](./skills/split-monolith-files/SKILL.md)**: 巨型单体文件智能拆分，防止超出大模型 Context 窗口阈值。
* **[kv-keepalive](./skills/kv-keepalive/SKILL.md)**: 针对长耗时后台任务，周期性唤醒 Agent 维持大模型（如 Opus）的 KV Cache 热度。

## Installation & Usage

### 方式一：发送直链 (推荐)
直接在聊天中将任意 Skill 的 GitHub Raw 链接发送给你的 Agent。

以安装 `notebooklm` 为例，直接发送给 Agent：
```text
请安装并使用这个技能：
https://github.com/RyderFreeman4Logos/agent-skills-collection/raw/refs/heads/main/skills/notebooklm/SKILL.md
```

### 方式二：包管理器
如果你正在开发特定支持 NPM/NPX 指令的 AI Agent 系统：
```bash
npx skills add https://github.com/RyderFreeman4Logos/agent-skills-collection
```

## License
Apache-2.0
