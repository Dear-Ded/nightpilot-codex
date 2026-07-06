# Quickstart

This guide starts NightPilot against an existing Codex project with the lowest possible takeover
cost.

## 1. Install

```powershell
git clone https://github.com/Dear-Ded/nightpilot-codex <plugins-dir>/codex-autonomous-dev
codex plugin add codex-autonomous-dev@personal
```

If plugin loading is not available, use the user-level skill fallback from the main README.

## 2. Open The Target Project

Open Codex in the project you want NightPilot to manage.

Use one sentence:

```text
Use NightPilot / 夜航员 ($codex-autonomous-dev) to take over this project in full-auto unattended development mode. Goal: finish the product according to my requirements. Execute directly; do not only give steps.
```

Chinese:

```text
使用 NightPilot / 夜航员（$codex-autonomous-dev）接管当前项目，进入全自动无人开发模式。目标是：按我的需求持续开发完成这个项目。请直接执行，不要只给步骤。
```

## 3. Expected First Run

NightPilot should run the low-cost activation path:

```powershell
python <controller> activate --goal "<goal>"
```

If `python` is not a real interpreter on Windows, use the Python executable reported by the Codex
workspace runtime, or copy the exact `nextCommand` printed by `activate`. NightPilot now prints a
resume command with the Python executable that actually ran the controller.

That command performs:

1. project state initialization;
2. project Codex child-command hardening;
3. optional future Codex default hardening when `--harden-global` is used;
4. goal adoption and task queue seeding;
5. cleanup according to retention policy;
6. readiness audit.

For actual long-running execution:

```powershell
python <controller> activate --goal "<goal>" --start-loop
```

To also harden future ordinary Codex sessions, opt in explicitly:

```powershell
python <controller> activate --goal "<goal>" --harden-global
```

For an already-running old workflow, run this once to retrofit queued prompts with the latest
runtime guardrails:

```powershell
python <controller> retrofit-state
```

## 4. Sleep-Ready Check

Before leaving the machine unattended:

```powershell
python <controller> sleep-ready
```

The report shows:

- whether ready tasks exist;
- whether resource pressure is blocking;
- current memory and disk headroom;
- auth and network blocker counts;
- parent Codex session limitations;
- recommended next action.

## 5. Status And Resume

```powershell
python <controller> status
python <controller> recall-context
python <controller> run-loop --max-cycles 0
```

NightPilot stores state in `.codex-autonomous/`, so a new Codex conversation can resume from files
instead of relying on long chat memory.

## 6. Safe Stop Conditions

NightPilot should park a task or ask for help when it hits:

- external login or OAuth;
- payment;
- missing secrets or credentials;
- broad deletion or reset;
- irreversible publishing or production changes;
- sustained memory or disk pressure.

Network failures are handled by classification, bounded backoff, retry, or parking the affected
task. They must not trigger OS network rewrites, Codex restarts/reinstalls, or attempts to build a
replacement Codex.

## 7. Release Hygiene

Before publishing a package:

```powershell
python <controller> release-check --path <publish-dir> --fail
```

After pushing to GitHub, apply the repository topics from
[`DISCOVERY.md`](DISCOVERY.md) so users can find it through GitHub search.
