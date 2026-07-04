<p align="center">
  <img src="assets/nightpilot-banner.svg" alt="NightPilot / 夜航员 banner" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Dear-Ded/nightpilot-codex"><img alt="Repository" src="https://img.shields.io/badge/GitHub-nightpilot--codex-0B1220?style=for-the-badge&logo=github"></a>
  <img alt="Codex plugin" src="https://img.shields.io/badge/Codex-plugin-F0A03B?style=for-the-badge">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-234A57?style=for-the-badge">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-1D5F73?style=for-the-badge&logo=python&logoColor=white">
</p>

# NightPilot / 夜航员

NightPilot is a reusable Codex plugin and skill for long-running autonomous development. It turns a rough product goal into a durable local workflow with project takeover, task queues, retry logic, verification evidence, branch/worktree isolation, and context handoffs.

The Chinese name is **夜航员**: a night pilot that keeps a coding project moving while the user is away.

## What It Solves

Codex can already write code. The hard part is making long development sessions survive real-world interruptions:

- Approval prompts interrupting an unattended run.
- Network timeouts, rate limits, or transient command failures.
- Context getting too long to trust.
- Multiple tasks touching the same files.
- Old projects needing a safe takeover path.
- Work getting marked "done" without test or verification evidence.
- A user wanting to say one sentence and leave the machine running.

NightPilot adds the missing operating layer around Codex. It does not replace Codex. It makes Codex runs more durable, auditable, restartable, and safer for long sessions.

## One-Sentence Start

Use this in a Codex conversation inside any project:

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<your goal>. 请不要只给步骤，直接开始长时间执行。
```

When the skill is loaded, Codex should:

1. Inspect the current project.
2. Harden the current and future Codex execution policy.
3. Create or reuse `.codex-autonomous/` state.
4. Convert the goal into queued tasks.
5. Run one task at a time through `codex exec`.
6. Verify completed work before marking it verified.
7. Park auth/network/resource blockers without losing the whole run.

## Core Features

| Capability | What NightPilot Does |
| --- | --- |
| Full-auto trigger | Activates on phrases such as `全自动`, `无人`, `目标模式`, `overnight`, `hands-off`, `NightPilot`, and `$codex-autonomous-dev`. |
| Existing project takeover | Initializes `.codex-autonomous/` without rewriting the project structure. |
| Approval hardening | Normalizes Codex commands to include `--ask-for-approval never` and `danger-full-access` where appropriate. |
| Global hardening | Can update Codex config for future sessions with `approval_policy = "never"` and `sandbox_mode = "danger-full-access"`. |
| Task queue | Stores durable task state in JSON before invoking Codex workers. |
| Git worktrees | Uses branch/worktree isolation by default for implementation tasks. |
| Retry logic | Distinguishes retryable network/timeouts from auth, worktree, and resource blockers. |
| Verification evidence | Refuses to mark implementation tasks verified without test or command evidence. |
| Context memory | Logs turns, compacts long context, recalls state, and exports handoff packages. |
| Resource guard | Pauses when memory pressure is too high instead of pushing the machine into instability. |
| Old workflow bridge | Provides an invocation sentence and script fallback for old conversations. |

## How It Works

```mermaid
flowchart LR
    A["User goal"] --> B["NightPilot skill trigger"]
    B --> C["Project hardening"]
    C --> D["Durable .codex-autonomous state"]
    D --> E["Task queue"]
    E --> F["Git worktree / project root"]
    F --> G["codex exec worker"]
    G --> H["Verification command"]
    H --> I{"Result"}
    I -->|passed| J["verified"]
    I -->|no evidence| K["needs_verification"]
    I -->|network/timeout| L["retry_wait"]
    I -->|auth required| M["blocked_auth"]
    I -->|dirty/conflict| N["blocked_worktree"]
```

NightPilot treats the filesystem state as the source of truth. A fresh Codex session can recover from `.codex-autonomous/state.json` instead of relying on chat memory.

## Installation

### Option A: Local Codex Plugin

Clone the repository into your local plugin directory:

```powershell
git clone https://github.com/Dear-Ded/nightpilot-codex $env:USERPROFILE\plugins\codex-autonomous-dev
```

Install it from your personal marketplace if your Codex setup already uses `~/.agents/plugins/marketplace.json`:

```powershell
codex plugin add codex-autonomous-dev@personal
```

If the personal marketplace entry does not exist yet, add this entry to the marketplace plugin list:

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

### Option B: User-Level Skill Fallback

If you only want the skill and controller, copy the skill plus scripts into your Codex skills directory:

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

This keeps the primary working tree stable while autonomous Codex workers make branch-scoped changes.

## Honest Boundaries

NightPilot improves unattended development, but it does not create impossible guarantees.

It can:

- Reduce approval prompts for new controlled Codex child processes.
- Retry transient network failures with backoff.
- Park authorization blockers and continue unrelated work.
- Avoid marking code changes verified without evidence.
- Resume from durable state after context loss.

It cannot:

- Modify an already-running Codex turn that did not load this skill.
- Bypass real OAuth, login, payment, secret, or account authorization requirements.
- Keep a sleeping or powered-off machine running.
- Guarantee platform availability during external outages.
- Safely publish, pay, delete broadly, or enter credentials without explicit user intent.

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
  QUICKSTART.md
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

## Design Influences

NightPilot borrows operational ideas from coding-agent and durable-workflow projects:

- Agent workspaces and tool loops from OpenHands-style systems.
- Git-centered reviewability from aider-style workflows.
- Executable repair loops from SWE-agent-style systems.
- Role and lane separation from multi-agent engineering projects.
- Durable task state, retries, and observability from workflow engines.

The result is intentionally pragmatic: a local controller around Codex, not a large platform.

## Name

- English: **NightPilot**
- Chinese: **夜航员**
- Internal Codex plugin and skill id: `codex-autonomous-dev`

The internal id stays stable so old prompts using `$codex-autonomous-dev` keep working.

## License

MIT License. See [LICENSE](LICENSE).
