<p align="center">
  <img src="assets/nightpilot-banner.svg" alt="NightPilot / Ye Hang Yuan banner" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Dear-Ded/nightpilot-codex"><img alt="Repository" src="https://img.shields.io/badge/GitHub-nightpilot--codex-0B1220?style=for-the-badge&logo=github"></a>
  <img alt="Codex plugin" src="https://img.shields.io/badge/Codex-plugin-F0A03B?style=for-the-badge">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-234A57?style=for-the-badge">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-1D5F73?style=for-the-badge&logo=python&logoColor=white">
</p>

<p align="center">
  <strong>Language</strong>
  <br>
  <a href="README.md">English</a>
  ·
  <a href="README.zh-CN.md">简体中文</a>
</p>

<h1 align="center">NightPilot</h1>

<p align="center">
  <strong>Autonomous overnight development for Codex.</strong>
  <br>
  Turn one product goal into a durable local coding loop with task queues, retries, worktrees, verification evidence, and context handoffs.
</p>

<p align="center">
  <a href="#one-sentence-start"><strong>Start in one sentence</strong></a>
  ·
  <a href="docs/QUICKSTART.md"><strong>Quickstart</strong></a>
  ·
  <a href="docs/ARCHITECTURE.md"><strong>Architecture</strong></a>
  ·
  <a href="docs/FAQ.md"><strong>FAQ</strong></a>
  ·
  <a href="https://github.com/Dear-Ded/nightpilot-codex/releases"><strong>Releases</strong></a>
</p>

---

## Why NightPilot

Codex can already write code. NightPilot focuses on the harder problem: keeping long development work moving when the user is away.

It is built for projects that need:

- fewer approval interruptions in controlled Codex child processes;
- long-running local execution with visible task state;
- automatic task splitting and branch/worktree isolation;
- retry handling for transient network and command failures;
- verification evidence before implementation work is marked done;
- context compaction and handoff when a conversation gets too long;
- an old-project takeover path that does not rewrite the whole repository.

The Chinese name is **夜航员**: a pilot that keeps the project moving through the night.

## One-Sentence Start

Use this in a Codex conversation inside any project:

```text
Use $codex-autonomous-dev, also known as NightPilot / 夜航员. Enter full-auto unattended development mode, take over the current project, and work toward this goal: <your goal>. Do not just give me steps. Start long-running execution directly.
```

Chinese invocation:

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<你的目标>。请不要只给步骤，直接开始长时间执行。
```

When the skill is loaded, Codex should inspect the current project, harden execution policy, initialize `.codex-autonomous/`, seed a task queue, audit permissions, and start the run loop when the user asked to begin.

## Feature Overview

| Capability | What NightPilot Does |
| --- | --- |
| One-sentence activation | Triggers on `NightPilot`, `夜航员`, `$codex-autonomous-dev`, `full-auto`, `overnight`, `hands-off`, `全自动`, `无人`, and similar intent. |
| Existing project takeover | Initializes durable state without forcing a new project structure. |
| Approval hardening | Normalizes controlled Codex commands with unattended approval and full-access sandbox flags where appropriate. |
| Durable task queue | Stores queued/running/verified/blocked task state before launching workers. |
| Worktree isolation | Uses branch-scoped Git worktrees by default for implementation tasks. |
| Failure classification | Separates auth blockers, network retries, timeouts, worktree conflicts, command failures, and resource pressure. |
| Verification evidence | Leaves code-changing tasks as `needs_verification` unless focused verification evidence exists. |
| Context handoff | Logs key turns, compacts long context, recalls state, and exports handoff packages. |
| Resource guard | Pauses when memory pressure is too high instead of destabilizing the machine. |
| Old workflow bridge | Provides explicit wording and script fallback for old Codex conversations. |

## How It Works

```mermaid
flowchart LR
    A["User goal"] --> B["NightPilot skill trigger"]
    B --> C["Project hardening"]
    C --> D[".codex-autonomous state"]
    D --> E["Task queue"]
    E --> F["Git worktree or project root"]
    F --> G["codex exec worker"]
    G --> H["Verification command"]
    H --> I{"Result"}
    I -->|passed| J["verified"]
    I -->|no evidence| K["needs_verification"]
    I -->|network or timeout| L["retry_wait"]
    I -->|auth required| M["blocked_auth"]
    I -->|dirty or conflict| N["blocked_worktree"]
```

NightPilot treats project files as the source of truth. A fresh Codex session can recover from `.codex-autonomous/state.json` instead of relying on chat memory.

## Installation

### Local Codex Plugin

Clone this repository into your local plugin directory:

```powershell
git clone https://github.com/Dear-Ded/nightpilot-codex $env:USERPROFILE\plugins\codex-autonomous-dev
```

Install it from your personal marketplace if your Codex setup already uses `~/.agents/plugins/marketplace.json`:

```powershell
codex plugin add codex-autonomous-dev@personal
```

If the personal marketplace entry does not exist yet, add this plugin entry to the marketplace plugin list:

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

### User-Level Skill Fallback

If you only want the skill and controller, copy the skill and scripts into your Codex skills directory:

```powershell
$dest = "$env:USERPROFILE\.codex\skills\codex-autonomous-dev"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item .\skills\codex-autonomous-dev\* $dest -Recurse -Force
New-Item -ItemType Directory -Force -Path "$dest\scripts" | Out-Null
Copy-Item .\scripts\autonomous_dev*.py "$dest\scripts\" -Force
```

Then open a new Codex conversation and use the one-sentence start prompt.

## Controller Commands

Run these from a target project root. Replace `<controller>` with:

- `scripts/autonomous_dev.py` from this repository, or
- `~/.codex/skills/codex-autonomous-dev/scripts/autonomous_dev.py` after user-level skill installation.

```powershell
python <controller> init
python <controller> harden-global
python <controller> harden-project
python <controller> adopt-workflow --goal "Build the requested product end to end"
python <controller> audit-permissions
python <controller> run-loop --max-cycles 0
```

Useful inspection commands:

```powershell
python <controller> status
python <controller> doctor
python <controller> recall-context
python <controller> export-context-handoff
```

## Project State

NightPilot creates this directory inside the target project:

```text
.codex-autonomous/
  config.json
  state.json
  runs/
  logs/
```

For Git projects, the default strategy is a sibling worktree directory:

```text
../<repo-name>-codex-worktrees/<task-id>/
```

This keeps the primary working tree stable while autonomous workers make branch-scoped changes.

## Honest Boundaries

NightPilot improves unattended development, but it does not create impossible guarantees.

It can:

- reduce approval prompts for new controlled Codex child processes;
- retry transient network failures with backoff;
- park authorization blockers and continue unrelated work;
- avoid marking code changes verified without evidence;
- resume from durable state after context loss.

It cannot:

- modify an already-running Codex turn that did not load the skill;
- bypass real OAuth, login, payment, secret, or account authorization requirements;
- keep a sleeping or powered-off machine running;
- guarantee platform availability during external outages;
- safely publish, pay, delete broadly, or enter credentials without explicit user intent.

## Repository Layout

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

## Validation

Run controller self-tests:

```powershell
python scripts/autonomous_dev_selftest.py
```

Validate the plugin with Codex's plugin validator when available:

```powershell
python <path-to-plugin-creator>\scripts\validate_plugin.py .
```

Validate the skill with Codex's skill validator when available:

```powershell
python <path-to-skill-creator>\scripts\quick_validate.py skills\codex-autonomous-dev
```

## Design Notes

NightPilot borrows operational ideas from modern coding-agent and durable-workflow systems: visible agent workspaces, Git-centered reviewability, executable repair loops, role-separated work lanes, durable state, retries, and observable handoffs.

The result is intentionally pragmatic: a local controller around Codex, not a large platform.

## Name

- English: **NightPilot**
- Chinese: **夜航员**
- Internal Codex plugin and skill id: `codex-autonomous-dev`

The internal id stays stable so old prompts using `$codex-autonomous-dev` keep working.

## License

MIT License. See [LICENSE](LICENSE).
