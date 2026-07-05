# NightPilot Requirements Lock

This packaged copy mirrors the installed skill's `NIGHTPILOT_REQUIREMENTS_LOCK.md`.
For local installs, the source-of-truth file lives in the installed
`codex-autonomous-dev` skill directory:

```text
<codex-skills-dir>/codex-autonomous-dev/NIGHTPILOT_REQUIREMENTS_LOCK.md
```

The locked direction is:

- NightPilot is a lightweight Codex autonomy layer, not a replacement for Codex internals.
- It must reduce interruptions from approval prompts, network instability, long context drift,
  task drift, branch conflicts, and resource pressure.
- It must support old conversations through a short invocation sentence plus user-level skill
  fallback.
- Old-conversation takeover must be low-cost: one short sentence should be enough for a
  non-technical user to ask Codex to locate the installed controller, adopt the current project,
  harden supported permission paths, audit readiness, and continue.
- It must keep durable state in `.codex-autonomous/`, not in the chat.
- It must handle authorization honestly: harden supported Codex command/config paths, park real
  external auth blockers, and continue unrelated tasks.
- It must handle network instability with boring bounded recovery only: classify, retry/backoff,
  park, and continue independent work. It must not rewrite OS network configuration, restart or
  reinstall Codex, create a replacement Codex, or attempt to rewrite Codex.
- It must stay light: no heavy daemon, no required database, no unbounded sub-agent parallelism, and
  conservative resource defaults.
- It must include trigger hardening, permission audit, network retry classification, context
  compaction/handoff, branch/worktree isolation, sub-agent lanes where available, resource guards,
  retention cleanup, self-tests, local reinstall, and GitHub documentation updates.
- Release work must include privacy cleaning and package manifest review so no local usernames,
  absolute machine paths, private project names, logs, caches, state files, screenshots, secrets,
  browser profiles, or run artifacts are published.

Do not change implementation direction without first updating the installed source-of-truth file.
