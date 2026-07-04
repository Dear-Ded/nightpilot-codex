# Architecture

NightPilot is a thin autonomous operating layer around Codex. It stores durable state locally, launches Codex workers one task at a time, and records verification evidence before marking tasks complete.

## Components

```text
NightPilot plugin
  .codex-plugin/plugin.json
  skills/codex-autonomous-dev/SKILL.md
  scripts/autonomous_dev.py
  scripts/autonomous_dev_selftest.py
```

### Skill

The skill is the activation and operating policy. It tells Codex when to use NightPilot, how to resolve the controller script, and what to do when the user asks for long-running or unattended work.

Primary triggers:

- `NightPilot`
- `夜航员`
- `$codex-autonomous-dev`
- `全自动`
- `无人`
- `目标模式`
- `overnight`
- `hands-off`
- `long-running`

### Controller

`scripts/autonomous_dev.py` is the deterministic controller. It owns:

- project initialization;
- project and global hardening;
- task queue creation;
- run loop;
- worktree preparation;
- subprocess execution;
- failure classification;
- verification result recording;
- status and context handoff exports.

### State Directory

Each target project gets:

```text
.codex-autonomous/
  config.json
  state.json
  runs/
  logs/
```

`state.json` is the primary recovery source. The active chat is not treated as the system of record.

## Task Lifecycle

```text
ready -> running -> verified
ready -> running -> needs_verification
ready -> running -> retry_wait -> running
ready -> running -> blocked_auth
ready -> running -> blocked_worktree
ready -> running -> failed
```

Implementation tasks only become `verified` when verification evidence exists. If a task changes code and no verification runs, the task becomes `needs_verification`.

## Failure Classification

NightPilot classifies failures into categories so one problem does not stop the whole run:

| Category | Meaning | Behavior |
| --- | --- | --- |
| `auth_required` | Login, OAuth, token, 401/403, missing credentials | Park the task and continue unrelated work. |
| `network_transient` | DNS, timeout, rate limit, connection reset | Retry with backoff. |
| `worktree_conflict` | Dirty tree, merge conflict, branch conflict | Stop that task for review. |
| `timeout` | Worker exceeded budget | Retry with smaller scope or park. |
| `resource_pressure` | Low memory or system pressure | Pause instead of risking machine instability. |
| `command_failed` | Test or implementation failure | Allow repair attempts within the attempt budget. |

## Worktree Strategy

For Git repositories, NightPilot defaults to Git worktrees:

1. Create branch `auto/<task-id>`.
2. Create a sibling worktree under `../<repo-name>-codex-worktrees/<task-id>/`.
3. Run the Codex worker inside that worktree.
4. Run verification inside that worktree.
5. Do not merge automatically unless the user or project policy explicitly allows it.

This keeps the primary working tree stable during long runs.

## Permission Hardening

NightPilot has two hardening levels:

### Project Hardening

`harden-project` normalizes the controller's Codex command. It handles direct and wrapped commands such as:

```text
codex exec ...
cmd /c codex exec ...
```

It adds unattended approval and sandbox flags where appropriate:

```text
--ask-for-approval never
-s danger-full-access
```

### Global Hardening

`harden-global` updates Codex config for future sessions:

```toml
approval_policy = "never"
sandbox_mode = "danger-full-access"
```

This cannot change a Codex turn that is already running.

## Verification Policy

NightPilot records:

- command;
- working directory;
- exit code;
- duration;
- stdout/stderr tail;
- log path.

Recommended verification ladder:

1. Syntax or import checks.
2. Focused unit tests.
3. Smoke tests for changed surfaces.
4. Full acceptance checks for release-significant changes.

## Context Management

Long conversations degrade. NightPilot provides:

- `log-turn` for requirements, decisions, blockers, and next actions;
- `compact-context` for rolling summaries;
- `recall-context` for project status recovery;
- `export-context-handoff` for switching threads;
- `export-handoffs --only-ready` for sub-task handoff prompts.

## Design Principle

NightPilot is intentionally local and inspectable:

- State is JSON files.
- Logs are files.
- Workers are normal `codex exec` commands.
- Verification is ordinary shell commands.
- Git branches and worktrees are visible.

This keeps the workflow understandable and recoverable.
