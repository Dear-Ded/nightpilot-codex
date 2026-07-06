---
name: codex-autonomous-dev
description: NightPilot / 夜航员: reusable autonomous Codex development workflow for long-running, unattended, goal-mode, overnight, full-auto, hands-off, low-interruption software development. Use when the user mentions NightPilot, 夜航员, $codex-autonomous-dev, codex-autonomous-dev, 全自动, 无人开发, 长时间开发, 目标模式, 撒手不管, 睡觉也能跑, 老工作流接管, 不要一直申请权限, 网络波动不中断, 自动创建分支, or similar intent.
---

# NightPilot / 夜航员

## Purpose

NightPilot is a lightweight operating layer around original Codex. It helps Codex run long
development sessions with fewer interruptions by using durable local state, permission hardening
where Codex supports it, task queues, branch/worktree isolation, retry classification, context
handoffs, resource guards, and verification evidence.

NightPilot is Codex-coupled. It augments a Codex conversation, Codex CLI session, or explicit
user-started Codex project context. It is not a standalone agent, daemon, scheduler, or replacement
Codex runtime, and it must not initiate unrelated work outside the selected project and goal.

It does not bypass Codex internals, real account authorization, payment, CAPTCHA, missing secrets,
or platform outages.

Critical hallucination guard: when the network fails, do not rewrite network configuration, edit
DNS/proxy/firewall/router settings, restart or reopen the parent Codex app, reinstall Codex,
create a replacement Codex, or attempt to rewrite Codex. Classify the failure, retry with bounded
backoff when safe, park the affected task if needed, and continue independent local work.

Before changing this workflow, read `NIGHTPILOT_REQUIREMENTS_LOCK.md`. That file is the current
source of truth for product direction and acceptance criteria.

## Trigger Policy

Use this skill whenever the user asks for long-running, unattended, full-auto, autonomous,
goal-mode, overnight, hands-off, or old-workflow takeover development.

Common trigger phrases include:

- English: `long-running`, `unattended`, `full-auto`, `autonomous`, `goal mode`, `overnight`,
  `hands-off`, `keep running`, `no approval prompts`, `take over this project`, `start now`.
- Brand/plugin names: `NightPilot`, `夜航员`, `$codex-autonomous-dev`, `codex-autonomous-dev`.
- Chinese: `长时间开发`, `无人开发`, `目标模式`, `全自动`, `自动跑`, `自动开发`, `自动创建分支`,
  `撒手不管`, `睡觉也能跑`, `人不在也继续`, `不要一直申请权限`, `不要中断`,
  `网络波动不中断`, `授权不中断`, `接管当前项目`, `老对话接管`, `直接开始全自动开发`.

When triggered, do not merely explain the workflow. Inspect the current project, initialize or reuse
`.codex-autonomous/`, harden supported Codex permission paths, adopt the goal, audit readiness, and
start the run loop when the user asked for execution.

Default to `aggressive` autonomy unless the user explicitly asks for caution.

## One-Sentence Activation

Recommended sentence for any old or new Codex conversation:

```text
使用 NightPilot / 夜航员（$codex-autonomous-dev）接管当前项目，进入全自动无人开发模式。目标是：<写你的目标>。请直接执行，不要只给步骤。
```

If the skill is loaded, run this low-cost activation command from the current project root:

```powershell
python <controller> activate --goal "<写你的目标>" --start-loop
```

Use `--start-loop` only when the user asked to actually begin long-running execution. Without
`--start-loop`, `activate` prepares the project, seeds tasks, audits readiness, and prints a
sleep-ready report.

Use `--harden-global` only when the user explicitly wants future ordinary Codex sessions hardened.

For an already-running old NightPilot workflow, also run this once from the project root when safe:

```powershell
python <controller> retrofit-state
```

This writes the current runtime guardrails into queued task prompts so older controller loops can
pass them to future Codex workers even before the loop process is restarted.

## Controller Resolution

Resolve `<controller>` in this order:

1. `scripts/autonomous_dev.py` relative to this skill directory.
2. `../../scripts/autonomous_dev.py` relative to this skill directory, for plugin installs.
3. `scripts/autonomous_dev.py` relative to the plugin root, when the plugin root is already known.
4. If the bundled Python is needed on this machine, use the Codex workspace Python path reported by
   `load_workspace_dependencies`.

If the skill body is unavailable but the controller script exists, invoke the script directly from
the current project root.

## Direct-Start Workflow

When the user asks to begin:

1. Restate the business goal in one short sentence.
2. Inspect the current project root and existing `.codex-autonomous` state.
3. Run `activate --goal "<goal>" --start-loop` when safe.
4. If `activate` is not available, run this fallback sequence:
   `init`, `harden-project`, `adopt-workflow --goal "<goal>"`,
   `audit-permissions`, then `run-loop --max-cycles 0`.
   Add `harden-global` only when future-session hardening is explicitly requested.
5. Ask only before destructive operations, payments, external account authorization, bulk deletes,
   credential entry, publishing, or irreversible production changes.

## Core Workflow

Use this operating model:

- The active chat is not the source of truth. Use `.codex-autonomous/state.json`.
- NightPilot remains attached to the selected Codex-hosted project and goal; do not reposition it
  as an independent agent runtime.
- Convert the product goal into small queued tasks.
- Prefer one branch/worktree per implementation task.
- Run one Codex child task at a time by default. Do not run multiple implementation workers against
  the same `.codex-autonomous/state.json`.
- Treat the active controller as the single state owner. Parallel handoffs are for isolated
  scouting/review unless the state owner imports their results.
- Retry network/timeouts with bounded backoff and jitter.
- Park auth blockers and continue unrelated tasks.
- Never treat network failure as permission to change OS/network/Codex installation state.
- Compact long context and export handoffs before the conversation becomes unreliable.
- Verify implementation work before marking it `verified`.
- Pause or reduce work when memory, disk, or process pressure is high.
- Clean old run artifacts according to retention policy.

## Important Commands

```powershell
python <controller> activate --goal "Build the requested product" --start-loop
python <controller> activate --goal "Build the requested product"
python <controller> sleep-ready
python <controller> retrofit-state
python <controller> audit-permissions
python <controller> status
python <controller> doctor
python <controller> cleanup --dry-run
python <controller> privacy-scan --path <repo> --fail
python <controller> recall-context
python <controller> export-context-handoff
python <controller> export-handoffs --only-ready
python <controller> run-loop --max-cycles 0
```

Run self-tests after editing the skill or controller:

```powershell
python <controller-selftest>
```

## Operating Rules

- Be proactive in aggressive mode: inspect files, run diagnostics, search docs, and repair local
  failures before asking the user.
- Bounded network recovery only: retry, backoff, use existing configured mirrors/caches, or park the
  task. Do not rewrite machine networking or Codex itself.
- Do not stage, commit, push, reset, publish, or delete broadly unless explicitly requested or the
  project policy allows it.
- Do not overwrite dirty user work.
- Keep credentials, browser profiles, logs, caches, screenshots, local paths, and runtime state out
  of tracked files.
- Before GitHub release, run `privacy-scan --fail` against the publish directory.

## References

- Read `references/research-patterns.md` when revising the autonomous workflow.
- Read `references/operating-model.md` when the task needs branch strategy, sub-agent strategy, or
  failure handling.
