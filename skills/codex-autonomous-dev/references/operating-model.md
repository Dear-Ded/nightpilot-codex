# Operating Model

## State Machine

Use this task lifecycle:

```text
ready -> running -> verified
ready -> running -> needs_verification
ready -> running -> retry_wait -> running
ready -> running -> blocked_auth
ready -> running -> blocked_network
ready -> running -> blocked_worktree
ready -> running -> failed
```

## Branch Strategy

Default to Git worktrees:

1. Create branch `auto/<task-id>`.
2. Place worktree under a sibling directory, not inside the repo root when possible.
3. Run Codex inside that worktree.
4. Run verification inside that worktree.
5. Do not merge automatically unless the user or project policy explicitly allows it.

If the project has no Git repository:

1. Initialize `.codex-autonomous`.
2. Use filesystem snapshots or copied project folders before destructive changes.
3. Ask before initializing Git only if the project owner did not request project creation or takeover.

## Sub-Agent Strategy

Use sub-agents or separate Codex runs for:

- repository scouting;
- test/contract scouting;
- implementation;
- review;
- release hygiene.

Keep implementation agents narrow. Give each one:

- task id;
- branch/worktree path;
- exact goal;
- files to avoid;
- verification commands;
- stop conditions.

## Failure Handling

Classify failures:

- `auth_required`: OAuth/login/token/cookie/provider permission. Park task and continue unrelated tasks.
- `network_transient`: DNS, timeout, connection reset, rate limit. Retry with backoff, then park as
  `blocked_network` when attempts are exhausted.
- `worktree_conflict`: dirty tree, merge conflict, file ownership conflict. Stop that task.
- `timeout`: task exceeded budget. Retry once with smaller scope or park.
- `command_failed`: implementation or test failure. Let Codex repair within attempt budget.

Network failures have a strict recovery boundary:

- Retry the activity with bounded backoff and jitter.
- Use existing project-configured mirrors or caches if already present.
- Park the affected task when connectivity or external service access is required.
- Continue independent local tasks.
- Do not edit OS DNS, proxy, firewall, VPN, router, or network adapter settings.
- Do not restart, reopen, reinstall, replace, or reimplement Codex.

## Permission Hardening

Use `harden-project` to normalize the current project's controller command. It must handle direct
Codex commands and wrapped commands such as `cmd /c codex exec ...`.

Use `harden-global` only when the user's intent is future ordinary Codex sessions or old workflows
outside this controller. It updates the user's Codex config so new sessions default to
`approval_policy = "never"` and `sandbox_mode = "danger-full-access"`. This cannot change already
running Codex sessions.

Use `audit-permissions` before claiming unattended readiness. It must report:

- the project controller command;
- project autonomy and verification policy;
- ordinary Codex sandbox/approval status;
- whether the task queue is empty;
- active Codex/controller exec processes.

## Long Conversation Management

Do not treat the active chat as the system of record. Use `.codex-autonomous/state.json` and
conversation exports as the durable memory layer.

Use this context lifecycle:

```text
turn -> event log -> indexed decisions/blockers/questions -> rolling summary -> handoff package
```

Rules:

- Log important user requirements, agent decisions, blockers, and next actions with `log-turn`.
- Run `compact-context` after large requirement changes, after a major implementation phase, or before context becomes noisy.
- Use `recall-context` before resuming an old project, starting a new branch, or handing work to another Codex session.
- Use `export-context-handoff` before switching threads or when the active conversation becomes too long to trust.
- Keep exact source of truth in files; summaries are navigation aids, not replacements for project state.
- If auth or network failures appear in conversation, tag them as blockers so unrelated tasks can continue.

## Resource And Retention Policy

Long-running development must not become a resource leak.

Defaults:

- Run one Codex implementation worker at a time unless the project explicitly opts into more.
- Pause when free memory or disk space falls below configured thresholds.
- Keep run logs and artifacts under `.codex-autonomous/`, which is ignored by Git.
- Truncate large logs to the configured tail size.
- Remove old run directories by count and age.
- Run `privacy-scan --fail` before publishing a plugin package or public repository update.

This follows mature workflow-runner practice: durable state is retained, but raw logs, caches, and
intermediate artifacts have bounded retention.

## Verification

Always record:

- command;
- working directory;
- exit code;
- duration;
- stdout/stderr tail;
- artifact paths.

Do not mark implementation tasks `verified` unless verification evidence exists. If a task changes
code and no verification command is configured or discoverable, leave it as `needs_verification`.
Scouting, planning, triage, audit, and review-only tasks may be verified by a clean agent result
when no code was changed.

Prefer this verification ladder:

1. Syntax/import checks.
2. Focused unit tests.
3. Smoke tests for changed surfaces.
4. Full acceptance only for release-significant changes.

## Aggressive Autonomy

In aggressive autonomy, the worker should solve local problems before blocking:

- Inspect files, logs, configs, dependency manifests, and existing tests.
- Run safe diagnostics and focused verification without asking.
- Search current documentation when needed.
- Use browser or computer-use tools when available and when they are the practical non-destructive path.
- Retry network and command failures with smaller scoped alternatives before parking the task.
- Keep network recovery boring: retry/backoff/park; never rewrite system networking or Codex.
- Stop only for external account authorization, payment, missing secrets, destructive deletion/reset, or resource pressure.

## Status Report

A fresh Codex session must be able to answer:

- What is the current goal?
- Which tasks are ready, running, verified, blocked, or failed?
- Which branch/worktree owns each task?
- What verification passed?
- What exact authorization is needed?
- What is the safest next task?
