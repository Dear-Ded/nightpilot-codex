---
name: codex-autonomous-dev
description: NightPilot / 夜航员 reusable autonomous Codex development workflow for any software project. Use whenever the user mentions NightPilot, 夜航员, codex-autonomous-dev, or asks Codex to start or improve long-running unattended development, full-auto execution, goal mode, autonomous mode, overnight work, hands-off coding, self-running workflows, automatic branch/task splitting, reduced approval prompts, network-resilient execution, old workflow takeover, or similar Chinese intents such as 长时间开发、无人开发、目标模式、全自动、自动跑、自动开发、自动创建分支、撒手不管、睡觉也能跑、人不在也继续、不要一直申请权限、不要中断、网络波动不中断、授权不中断、接管当前项目、直接开始全自动开发.
---

# NightPilot / 夜航员

## Purpose

Turn a rough product request into a durable autonomous development run that can survive long sessions, network failures, authorization blockers, and context resets.

Use this skill for project creation, project takeover, branch-per-task development, long-running Codex work, automatic verification, and reusable full-auto development setups.

## Trigger Policy

If a user asks for long-running, unattended, full-auto, goal-mode, overnight, or hands-off development, treat that as a request to activate this skill even if they do not name it.

Common trigger phrases include:

- English: `long-running`, `unattended`, `full-auto`, `autonomous`, `goal mode`, `overnight`, `hands-off`, `keep running`, `no approval prompts`, `take over this project`, `start now`.
- Brand and plugin names: `NightPilot`, `夜航员`, `$codex-autonomous-dev`, `codex-autonomous-dev`.
- Chinese: `长时间`, `无人`, `目标模式`, `全自动`, `自动跑`, `自动开发`, `自动创建分支`, `撒手不管`, `睡觉也能跑`, `人不在也继续`, `不要一直申请权限`, `不要中断`, `网络波动不中断`, `授权不中断`, `接管当前项目`, `直接开始`.

When triggered, do not merely explain the workflow. Inspect the current project, harden the current and global Codex execution policy, adopt the workflow, seed tasks, audit permissions, then start autonomous execution when the user asked to begin.

Default to `aggressive` autonomy unless the user explicitly asks for caution.

## One-Sentence Activation

The recommended user sentence for any project is:

```text
使用 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<把我要做成什么写在这里>。请不要只给步骤，直接开始长时间执行。
```

If the user says the sentence above or any close variant, execute the direct-start workflow:

1. Restate the business goal in one short sentence.
2. Inspect the current project root and existing `.codex-autonomous` state.
3. Run `scripts/autonomous_dev.py init`.
4. Run `scripts/autonomous_dev.py harden-global`.
5. Run `scripts/autonomous_dev.py harden-project`.
6. Run `scripts/autonomous_dev.py adopt-workflow --goal "<goal from the user sentence>"`.
7. Run `scripts/autonomous_dev.py audit-permissions`.
8. If the queue is non-empty, run `scripts/autonomous_dev.py run-loop --max-cycles 0` for continuous operation.
9. If the queue is empty, infer safe first tasks from project docs and source layout, add them, then start the run loop.

Only ask the user before destructive operations, payments, external account authorization, bulk deletes, credential entry, publishing, or irreversible production changes.

## Old Conversation Invocation

In older Codex conversations, the user should be able to invoke the plugin by saying:

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<目标>。如果没有自动加载 skill，请直接运行 NightPilot 控制器的 init、harden-global、harden-project、adopt-workflow、audit-permissions，然后开始 run-loop。
```

When this wording appears, do not stop at an explanation. Run the direct-start workflow from this skill. If the skill body is unavailable but the controller script exists, invoke the script directly from the current project root.

Resolve the controller script in this order:

1. `scripts/autonomous_dev.py` relative to the skill directory, for user-level skill installs.
2. `../../scripts/autonomous_dev.py` relative to the skill directory, for plugin installs.
3. `scripts/autonomous_dev.py` relative to the plugin root, when the plugin root is already known.

## Core Workflow

1. Restate the business goal and success criteria in plain language.
2. Inspect the target project before asking questions.
3. For an existing workflow, run `scripts/autonomous_dev.py harden-project` to normalize unattended Codex command policy.
4. For a project that should be taken over, run `scripts/autonomous_dev.py adopt-workflow --goal "<goal>"` to initialize durable state and seed work if needed.
5. Create or reuse a durable state directory with `scripts/autonomous_dev.py init`.
6. Convert the goal into small queued tasks with `add-task`.
7. Prefer one isolated Git branch or worktree per implementation task.
8. Run Codex non-interactively for one task at a time with `run-once`.
9. Run configured verification after each task.
10. Classify failures as auth, network, worktree, timeout, or implementation failure.
11. Leave blocked tasks in state and continue independent tasks.
12. Log long conversation turns into `.codex-autonomous` and compact them before context gets noisy.
13. Summarize current state from the state file, not from memory.

## Operating Rules

- Do not rely on one chat session as the source of truth.
- Do not stage, commit, push, delete, or reset unless the user explicitly asks or the project policy allows it.
- Do not overwrite dirty user work; use worktrees when possible.
- Treat authorization as a local blocker, not a global stop.
- Treat network failures as retryable with backoff.
- In aggressive autonomy, proactively inspect files, run safe diagnostics, search docs, use available browser/computer-use tools when useful, and repair local failures before asking the user.
- Do not mark implementation tasks verified unless verification evidence exists; tasks without verification must remain `needs_verification` unless they are scouting/planning/review-only tasks.
- Keep credentials, browser profiles, logs, and runtime state out of tracked files.
- Prefer focused tests before broad acceptance.
- Record every task prompt, verification command, result, and next action.

## Script Quick Start

From any project root:

```powershell
python <controller> init
python <controller> harden-project
python <controller> harden-global
python <controller> adopt-workflow --goal "Build the requested product end to end"
python <controller> audit-permissions
python <controller> seed-goal --goal "Build the requested product end to end"
python <controller> add-task --id first-pass --title "First autonomous implementation pass" --prompt "Inspect the project and close one safe high-value gap."
python <controller> status
python <controller> doctor
python <controller> log-turn --role user --text "Important requirement or decision"
python <controller> compact-context
python <controller> recall-context
python <controller> export-context-handoff
python <controller> export-handoffs --only-ready
python <controller> run-once
```

Run self-tests after editing this skill or controller:

```powershell
python <controller-selftest>
```

Create a new project with an autonomous task queue:

```powershell
python <controller> new-project --path C:\work\my-product --name "My Product" --goal "Build the requested product"
```

For continuous local operation:

```powershell
python <controller> run-loop --max-cycles 0
```

## References

- Read `references/research-patterns.md` when designing or revising the autonomous workflow.
- Read `references/operating-model.md` when the task needs branch strategy, sub-agent strategy, or failure handling.

## Default Architecture

Use this structure in the target project unless the repo already has an equivalent:

```text
.codex-autonomous/
  config.json
  state.json
  runs/
  logs/
```

For Git projects, use sibling worktrees by default:

```text
../<repo-name>-codex-worktrees/<task-id>/
```

This keeps the primary working tree stable while autonomous workers make branch-scoped changes.
