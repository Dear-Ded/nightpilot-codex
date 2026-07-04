<p align="center">
  <img src="assets/nightpilot-banner.svg" alt="NightPilot / 夜航员 横幅" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Dear-Ded/nightpilot-codex"><img alt="Repository" src="https://img.shields.io/badge/GitHub-nightpilot--codex-0B1220?style=for-the-badge&logo=github"></a>
  <img alt="Codex plugin" src="https://img.shields.io/badge/Codex-plugin-F0A03B?style=for-the-badge">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-234A57?style=for-the-badge">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-1D5F73?style=for-the-badge&logo=python&logoColor=white">
</p>

<p align="center">
  <strong>语言</strong>
  <br>
  <a href="README.md">English</a>
  ·
  <a href="README.zh-CN.md">简体中文</a>
</p>

<h1 align="center">NightPilot / 夜航员</h1>

<p align="center">
  <strong>让 Codex 在夜里也能持续推进项目。</strong>
  <br>
  把一句产品目标变成可恢复、可审计、可验证的本地自动开发循环：任务队列、重试、worktree、验证证据和上下文交接。
</p>

<p align="center">
  <a href="#一句话启动"><strong>一句话启动</strong></a>
  ·
  <a href="docs/QUICKSTART.md"><strong>快速开始</strong></a>
  ·
  <a href="docs/ARCHITECTURE.md"><strong>架构</strong></a>
  ·
  <a href="docs/FAQ.md"><strong>FAQ</strong></a>
  ·
  <a href="https://github.com/Dear-Ded/nightpilot-codex/releases"><strong>Release</strong></a>
</p>

---

## 为什么需要 NightPilot

Codex 已经能写代码。NightPilot 解决的是更难的问题：用户离开电脑后，如何让开发工作长期、稳定、可恢复地继续推进。

它适合这些场景：

- 不希望受控 Codex 子进程频繁弹出授权确认。
- 希望本地长时间运行时有明确任务状态。
- 希望自动拆任务，并尽量用分支或 worktree 隔离修改。
- 希望网络波动、超时、命令失败时能分类重试或停放。
- 希望代码修改必须有验证证据，不能随便标记完成。
- 希望长对话变长后还能压缩上下文、导出交接包。
- 希望老项目被安全接管，而不是重写整个项目结构。

中文名 **夜航员**：像夜间飞行员一样，在用户不盯着电脑时继续带项目往前走。

## 一句话启动

在任何项目的 Codex 对话里输入：

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<你的目标>。请不要只给步骤，直接开始长时间执行。
```

英文调用：

```text
Use $codex-autonomous-dev, also known as NightPilot / 夜航员. Enter full-auto unattended development mode, take over the current project, and work toward this goal: <your goal>. Do not just give me steps. Start long-running execution directly.
```

skill 加载后，Codex 应该检查当前项目、硬化执行策略、初始化 `.codex-autonomous/`、创建任务队列、审计权限，并在用户要求开始时进入运行循环。

## 功能概览

| 能力 | NightPilot 做什么 |
| --- | --- |
| 一句话触发 | 识别 `NightPilot`、`夜航员`、`$codex-autonomous-dev`、`full-auto`、`overnight`、`hands-off`、`全自动`、`无人` 等意图。 |
| 接管老项目 | 初始化持久状态，不强行改造项目结构。 |
| 授权硬化 | 对受控 Codex 命令补齐无人审批和 full-access sandbox 参数。 |
| 持久任务队列 | 启动 worker 前先把 queued、running、verified、blocked 等状态写入本地 JSON。 |
| Worktree 隔离 | Git 项目默认使用分支级 worktree 执行实现任务。 |
| 失败分类 | 区分授权阻塞、网络重试、超时、worktree 冲突、命令失败和资源压力。 |
| 验证证据 | 改代码的任务没有验证证据时保留为 `needs_verification`，不虚假标记完成。 |
| 上下文交接 | 记录关键轮次、压缩长上下文、恢复状态并导出交接包。 |
| 资源保护 | 内存压力过高时暂停，避免把电脑拖死。 |
| 老工作流桥接 | 为旧 Codex 对话提供明确调用句和脚本回退方案。 |

## 工作方式

```mermaid
flowchart LR
    A["用户目标"] --> B["NightPilot skill 触发"]
    B --> C["项目硬化"]
    C --> D[".codex-autonomous 状态"]
    D --> E["任务队列"]
    E --> F["Git worktree 或项目根目录"]
    F --> G["codex exec worker"]
    G --> H["验证命令"]
    H --> I{"结果"}
    I -->|通过| J["verified"]
    I -->|无证据| K["needs_verification"]
    I -->|网络或超时| L["retry_wait"]
    I -->|需要授权| M["blocked_auth"]
    I -->|脏树或冲突| N["blocked_worktree"]
```

NightPilot 把项目文件当作事实来源。新的 Codex 会话可以从 `.codex-autonomous/state.json` 恢复，而不是依赖聊天记忆。

## 安装

### 本地 Codex 插件

把仓库克隆到本地插件目录：

```powershell
git clone https://github.com/Dear-Ded/nightpilot-codex $env:USERPROFILE\plugins\codex-autonomous-dev
```

如果你的 Codex 已经使用 `~/.agents/plugins/marketplace.json` 作为个人 marketplace，可以安装：

```powershell
codex plugin add codex-autonomous-dev@personal
```

如果个人 marketplace 里还没有条目，把下面这一段加入 `plugins` 列表：

```json
{
  "name": "codex-autonomous-dev",
  "source": {
    "source": "local",
    "path": "./plugins/codex-autonomous-dev"
  },
  "policy": {
    "installation": "AVAILABLE",
    "authentication": "ON_INSTALL"
  },
  "category": "Productivity"
}
```

### 用户级 Skill 回退安装

如果只想安装 skill 和控制器，可以复制到 Codex skills 目录：

```powershell
$dest = "$env:USERPROFILE\.codex\skills\codex-autonomous-dev"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item .\skills\codex-autonomous-dev\* $dest -Recurse -Force
New-Item -ItemType Directory -Force -Path "$dest\scripts" | Out-Null
Copy-Item .\scripts\autonomous_dev*.py "$dest\scripts\" -Force
```

然后打开新的 Codex 对话，使用“一句话启动”。

## 控制器命令

在目标项目根目录运行。把 `<controller>` 替换为：

- 本仓库里的 `scripts/autonomous_dev.py`；
- 或用户级 skill 安装后的 `~/.codex/skills/codex-autonomous-dev/scripts/autonomous_dev.py`。

```powershell
python <controller> init
python <controller> harden-global
python <controller> harden-project
python <controller> adopt-workflow --goal "Build the requested product end to end"
python <controller> audit-permissions
python <controller> run-loop --max-cycles 0
```

常用查看命令：

```powershell
python <controller> status
python <controller> doctor
python <controller> recall-context
python <controller> export-context-handoff
```

## 项目状态

NightPilot 会在目标项目内创建：

```text
.codex-autonomous/
  config.json
  state.json
  runs/
  logs/
```

Git 项目默认使用相邻 worktree 目录：

```text
../<repo-name>-codex-worktrees/<task-id>/
```

这样主工作区更稳定，自动 worker 的修改也更容易隔离和审查。

## 真实边界

NightPilot 能增强无人开发，但不能制造不可能的保证。

它可以：

- 减少新受控 Codex 子进程的授权弹窗；
- 对短暂网络失败进行退避重试；
- 把授权阻塞停放，继续处理无关任务；
- 避免没有验证证据就把代码修改标成完成；
- 上下文丢失后从本地状态恢复。

它不能：

- 改变已经运行中且没加载 skill 的 Codex 回合；
- 绕过真实 OAuth、登录、付款、密钥或账号授权；
- 让睡眠或关机的电脑继续运行；
- 保证外部平台不宕机；
- 在没有明确用户意图时安全地发布、付款、大量删除或输入凭据。

## 仓库结构

```text
.codex-plugin/
  plugin.json
assets/
  nightpilot-banner.svg
  nightpilot-mark.svg
docs/
  ARCHITECTURE.md
  FAQ.md
  LOCALIZATION.md
  QUICKSTART.md
README.zh-CN.md
scripts/
  autonomous_dev.py
  autonomous_dev_selftest.py
skills/
  codex-autonomous-dev/
    SKILL.md
    agents/openai.yaml
    references/
```

## 验证

运行控制器自测：

```powershell
python scripts/autonomous_dev_selftest.py
```

如果本地有 Codex 插件校验器：

```powershell
python <path-to-plugin-creator>\scripts\validate_plugin.py .
```

如果本地有 Codex skill 校验器：

```powershell
python <path-to-skill-creator>\scripts\quick_validate.py skills\codex-autonomous-dev
```

## 设计说明

NightPilot 借鉴了现代 coding-agent 和 durable-workflow 项目的做法：可见的 agent workspace、以 Git 为中心的审查方式、可执行修复循环、角色化工作通道、持久状态、重试和可观察交接。

最终目标很务实：它不是大型平台，而是围绕 Codex 的本地控制器。

## 名称

- 英文：**NightPilot**
- 中文：**夜航员**
- 内部 Codex 插件和 skill id：`codex-autonomous-dev`

内部 id 保持稳定，保证旧提示词里的 `$codex-autonomous-dev` 继续可用。

## License

MIT License. See [LICENSE](LICENSE).
