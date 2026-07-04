# FAQ

## Is NightPilot a replacement for Codex?

No. NightPilot is an operating layer around Codex. It helps Codex run long development workflows with queues, retries, verification, and handoffs.

## Can it make Codex run forever without any human input?

No. It can make unattended work more durable, but it cannot bypass real-world blockers.

NightPilot can handle:

- transient network failures;
- command failures within attempt budgets;
- context handoffs;
- task queue recovery;
- resource pressure pauses.

NightPilot cannot bypass:

- OAuth or login prompts;
- payment confirmations;
- missing secrets;
- powered-off or sleeping machines;
- platform outages;
- irreversible production publish decisions.

## Why does it use worktrees?

Worktrees let each implementation task run in its own branch-scoped directory. This lowers the chance that one autonomous task damages the main working tree or collides with another task.

## Will it commit or push automatically?

No, not by default. The operating policy avoids staging, committing, pushing, deleting, resetting, publishing, or paying unless the user explicitly asks or project policy allows it.

## Why does a task sometimes become `needs_verification`?

Because NightPilot refuses to claim an implementation task is verified without evidence. If code changed and no suitable test or verification command ran, the honest status is `needs_verification`.

## Can it work with old Codex conversations?

It can help on the next user turn if the old conversation receives an explicit invocation:

```text
使用 $codex-autonomous-dev，也就是 NightPilot / 夜航员。进入全自动无人开发模式，接管当前项目，目标是：<目标>。如果没有自动加载 skill，请直接运行 NightPilot 控制器的 init、harden-global、harden-project、adopt-workflow、audit-permissions，然后开始 run-loop。
```

It cannot mutate a model turn that is already in progress.

## Why not make it an MCP server?

The current version is a plugin plus skill plus local controller. That is enough for reusable project takeover and durable local state. An MCP server could be added later for deeper UI integration, but the core reliability model does not require it.

## Where is the state stored?

Inside the target project:

```text
.codex-autonomous/
```

This makes the workflow resumable from files instead of chat memory.

## Is it safe to run in any project?

It is designed to be cautious around destructive actions. Still, autonomous coding can modify files. For important repositories, keep backups and use Git. NightPilot defaults to worktree isolation when the project is a Git repository.

## What is the difference between `harden-project` and `harden-global`?

`harden-project` changes the current NightPilot controller configuration for this project.

`harden-global` changes Codex defaults for future sessions.

Neither can change a Codex execution that is already running.
