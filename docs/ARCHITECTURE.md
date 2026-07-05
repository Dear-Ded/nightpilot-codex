# Architecture

NightPilot is a thin autonomous operating layer around Codex. It keeps the workflow local,
inspectable, and recoverable.

## Components

```text
NightPilot plugin
  .codex-plugin/plugin.json
  skills/codex-autonomous-dev/SKILL.md
  scripts/autonomous_dev.py
  scripts/autonomous_dev_selftest.py
```

## Skill

The skill defines activation policy:

- broad Chinese and English long-running-development triggers;
- one-sentence old conversation takeover;
- direct-start workflow;
- Codex controller resolution;
- safety boundaries and forbidden recovery actions.

## Controller

`scripts/autonomous_dev.py` owns deterministic local operations:

- `activate` for low-cost takeover;
- `retrofit-state` for old-loop prompt guard injection;
- `harden-project` and `harden-global`;
- task queue creation;
- run loop and one-task execution;
- Git worktree preparation;
- subprocess execution;
- failure classification;
- verification evidence recording;
- context compacting and handoff export;
- resource checks;
- retention cleanup;
- privacy scan.

## State Directory

Each target project gets:

```text
.codex-autonomous/
  config.json
  state.json
  runs/
  handoffs/
```

`state.json` is the recovery source of truth. Chat history is useful context, not the system of
record.

## Task Lifecycle

```text
ready -> running -> verified
ready -> running -> needs_verification
ready -> running -> retry_wait -> running
ready -> running -> blocked_auth
ready -> running -> blocked_network
ready -> running -> blocked_worktree
ready -> running -> failed
```

Implementation tasks only become `verified` when verification evidence exists.

## Failure Classification

| Category | Meaning | Behavior |
| --- | --- | --- |
| `auth_required` | Login, OAuth, token, 401/403, missing credentials | Park the task and continue unrelated work. |
| `network_transient` | DNS, timeout, rate limit, connection reset | Retry with bounded backoff and jitter, then park as `blocked_network` when attempts are exhausted. |
| `worktree_conflict` | Dirty tree, merge conflict, branch conflict | Stop that task for review. |
| `timeout` | Worker exceeded budget | Retry with smaller scope or park. |
| `resource_pressure` | Low memory, low disk, or too many workers | Pause instead of risking device instability. |
| `command_failed` | Test or implementation failure | Allow repair attempts within the attempt budget. |

Network recovery is intentionally narrow: retry, backoff, park, and continue independent work. It
must not edit OS DNS/proxy/firewall/VPN/router settings, restart or reinstall Codex, reopen the
parent Codex app, or create a replacement Codex runtime.

## Worktree Strategy

For Git repositories, NightPilot defaults to Git worktrees:

1. create branch `auto/<task-id>`;
2. create a sibling worktree under `../<repo-name>-codex-worktrees/<task-id>/`;
3. run the Codex worker inside that worktree;
4. run verification inside that worktree;
5. do not merge automatically unless the user or project policy explicitly allows it.

## Permission Hardening

`harden-project` normalizes the controller's child Codex command. It adds non-interactive approval
and sandbox flags where supported:

```text
--ask-for-approval never
-s danger-full-access
```

`harden-global` updates future Codex defaults only when explicitly requested:

```toml
approval_policy = "never"
sandbox_mode = "danger-full-access"
```

This cannot change a Codex turn that is already running.

## Resource And Retention Model

NightPilot stays lightweight:

- JSON state files instead of a database;
- ordinary subprocesses instead of a resident daemon;
- one implementation worker by default;
- memory, disk, and active-worker checks;
- bounded run directory retention;
- log tail truncation;
- release privacy scanning.

## Design Principle

Borrow mature workflow patterns without importing their weight:

- durable state from workflow engines;
- retryable activities instead of whole-mission restarts;
- visible task queues;
- conservative concurrency;
- bounded cache/log retention;
- privacy review before release.
