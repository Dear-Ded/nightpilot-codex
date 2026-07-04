# Quickstart

This guide gets NightPilot running against an existing project.

## 1. Install

Clone the plugin:

```powershell
git clone https://github.com/Dear-Ded/nightpilot-codex $env:USERPROFILE\plugins\codex-autonomous-dev
```

Install from the personal marketplace:

```powershell
codex plugin add codex-autonomous-dev@personal
```

If your Codex setup does not have a personal marketplace entry yet, use the user-level skill fallback from the main README.

## 2. Open Your Target Project

Open Codex in the project you want NightPilot to manage.

Use this sentence:

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：把这个项目按我的需求持续开发完成。请不要只给步骤，直接开始长时间执行。
```

Replace the goal with a concrete outcome when possible:

```text
使用 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：完成登录、用户仪表盘、订单列表和基础测试。请不要只给步骤，直接开始长时间执行。
```

## 3. Expected First Run

NightPilot should do this:

1. Inspect the project.
2. Create `.codex-autonomous/`.
3. Harden project Codex command settings.
4. Harden future ordinary Codex sessions if requested.
5. Seed a task queue.
6. Audit approval and sandbox settings.
7. Start `run-loop --max-cycles 0` if the user asked to start.

## 4. Check Status

From the project root:

```powershell
python <controller> status
```

The status output reports:

- state file path;
- queue items and task status;
- auth block count;
- network block count;
- run count.

## 5. Pause and Resume

NightPilot stores state on disk. If a run stops, resume with:

```powershell
python <controller> recall-context
python <controller> run-loop --max-cycles 0
```

## 6. Old Conversation Invocation

If an older Codex conversation does not appear to auto-load the skill, use the explicit fallback wording:

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<目标>。如果没有自动加载 skill，请直接运行 NightPilot 控制器的 init、harden-global、harden-project、adopt-workflow、audit-permissions，然后开始 run-loop。
```

## 7. Safe Stop Conditions

NightPilot should stop or park a task for:

- external login or OAuth;
- missing secrets or credentials;
- payment;
- broad deletion or reset;
- irreversible publish or production change;
- sustained resource pressure.

These are intentional guardrails, not bugs.
