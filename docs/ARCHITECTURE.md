# Architecture

NightPilot is a thin autonomous operating layer around Codex. It keeps the workflow local,
inspectable, and recoverable.

It is Codex-coupled by design. NightPilot is activated from a Codex conversation, Codex CLI
session, or explicit user-started Codex project context. It can keep state and launch Codex child
workers, but it is not a standalone agent, daemon, scheduler, or replacement runtime.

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

The controller is a workflow owner, not an independent intelligence layer. It builds prompts,
records state, runs `codex exec`, and classifies results. Product reasoning and code changes still
come from Codex workers operating under Codex permissions and account/tool boundaries.

## Native Codex Integration

NightPilot uses a native-first integration model. If Codex already provides a mechanism, NightPilot
should call or guide that mechanism instead of rebuilding it:

- `codex exec` runs non-interactive implementation workers.
- `codex exec resume` and `codex resume` continue existing Codex sessions.
- `codex review` and `codex exec review` handle review lanes.
- `codex sandbox` and Codex sandbox/approval settings provide command isolation.
- Codex MCP and plugin systems provide external tool discovery and auth boundaries.
- Codex app thread, fork, handoff, and multi-agent tools provide background/thread/sub-agent
  primitives when the host exposes them.
- `codex doctor --json` provides installation, auth, config, network, sandbox, state, and thread
  diagnostics.

NightPilot keeps only the lightweight glue that Codex does not directly provide for unattended
project continuity: queue state, a single-controller lock, bounded retry classification,
resource/cache snapshots, context handoff files, policy drift detection, and retention cleanup.

See [`CODEX_NATIVE_INTEGRATION.md`](CODEX_NATIVE_INTEGRATION.md) for the mapping.

## Host Boundary

NightPilot has three host assumptions:

- a user or Codex session has selected the target project;
- a user or Codex session has provided the goal;
- ongoing work is resumed through Codex or an explicit user-started controller command.

State files may outlive the original chat so work can resume, but they do not authorize NightPilot
to start unrelated work on its own. Long loops are allowed only as part of the selected project and
goal.

## Coordination Boundary

NightPilot is not a multi-agent scheduler. The default architecture is one project, one state
directory, one active controller owner, and one implementation worker at a time.

Parallelism is deliberately narrow:

- implementation work is serialized through the project controller lock;
- scouting, review, and release hygiene can be exported as handoffs when they do not write the main
  queue directly;
- parallel lanes must use separate worktrees/branches and report back to the single state owner;
- two loops must never mutate the same `.codex-autonomous/state.json` concurrently.

This avoids the most dangerous failure mode for long unattended work: multiple Codex workers
believing they own the same task, branch, or verification state.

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

Worktrees isolate files; they do not replace state ownership. The controller lock still protects
the task queue from concurrent mutation.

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

The guiding constraint is augmentation over replacement: use files, JSON state, subprocess control,
and Codex configuration to strengthen long Codex sessions without building a parallel Codex.
