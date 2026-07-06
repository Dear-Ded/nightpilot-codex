# Project Management

NightPilot is managed as a Codex-coupled reliability layer, not as a standalone agent runtime.
Every release decision must preserve that product boundary.

## Product North Star

Help an existing Codex conversation or Codex CLI session run long, unattended development work with
fewer interruptions, durable state, safer recovery, and clearer handoffs.

NightPilot must not become an independent automation daemon that acts without a user-started Codex
context. The controller may run a long loop only after Codex or the user starts it for a specific
project and goal.

## Operating Model

- Product owner intent is captured in `skills/codex-autonomous-dev/NIGHTPILOT_REQUIREMENTS_LOCK.md`.
- Implementation scope is tracked through small tasks, each with explicit acceptance checks.
- Runtime behavior is validated through `scripts/autonomous_dev_selftest.py`, `doctor`, and
  `privacy-scan`.
- Release readiness requires a clean privacy scan, passing self-tests, updated docs, and a reviewed
  plugin manifest.

## Current Improvement Program

| Workstream | Objective | Status | Exit Criteria |
| --- | --- | --- | --- |
| Codex coupling | Make the product boundary explicit in docs, prompts, state, and audits. | Active | Activation, worker prompts, and architecture all state that NightPilot augments Codex instead of replacing it. |
| Native adaptation | Prefer Codex built-in mechanisms over local reimplementation. | Active | Docs and doctor output map Codex-native capabilities to NightPilot responsibilities. |
| Startup reliability | Avoid broken `python <controller>` instructions on machines where `python` is a stub. | Active | `activate` reports a runnable command using the current Python executable. |
| Safety guardrails | Reduce damage from long unattended runs. | Active | Worker prompts forbid standalone agent behavior, forbidden recovery actions, broad deletes, resets, payment, and publishing. |
| Coordination safety | Prevent multi-loop and multi-worker confusion. | Active | One project has one active controller owner by default; parallel handoffs cannot mutate shared queue state. |
| Verification discipline | Prevent false completion claims. | Active | Implementation tasks require verification evidence or become `needs_verification`. |
| Release hygiene | Keep public packages free of local state and private paths. | Active | `privacy-scan --fail` passes before release. |

## Reliability Features

These features are intentionally lightweight and local:

- Atomic JSON state writes prevent partial state files after crashes or power loss.
- Project-level controller lock prevents multiple loops from mutating one queue.
- Task run records store prompt, run metadata, verification evidence, policy drift, and final
  message path when Codex provides one.
- Resource snapshots track memory, disk, active Codex exec count, run count, handoff count, log
  size, and npm cache size.
- Run-loop backoff avoids hot-looping when the queue is empty or another controller owns the lock.
- Policy drift detection catches attempts to become a standalone daemon, replace Codex, rewrite OS
  networking, publish/pay/enter credentials, or run parallel state owners.
- Release check runs self-tests, doctor, and privacy scan through one command.
- Tool policy allows Codex-native sub-agents and device control only as bounded, non-destructive
  support for the current Codex-hosted task.

## Risk Register

| Risk | Impact | Mitigation | Owner |
| --- | --- | --- | --- |
| The project drifts into a standalone agent or daemon. | Users may expect behavior outside Codex safety and permission boundaries. | Keep Codex-coupling requirements in the lock file, runtime guard, architecture, and doctor checks. | Maintainer |
| Multiple loops or workers mutate the same state. | Tasks can be duplicated, verified incorrectly, or overwrite each other's work. | Use a project-level controller lock and treat parallel lanes as isolated handoffs unless a single state owner imports results. | Maintainer |
| NightPilot duplicates Codex mechanisms. | The plugin becomes brittle, heavy, and inconsistent with Codex releases. | Keep `CODEX_NATIVE_INTEGRATION.md` current and make `doctor` report native capability availability. | Maintainer |
| `danger-full-access` child processes make unsafe edits. | Broad filesystem damage during unattended work. | Prefer worktrees, narrow prompts, explicit blocked actions, no auto commit/push, and verification gates. | Maintainer |
| Bare `python` does not work on Windows. | Activation succeeds but resume commands fail for non-technical users. | Emit resume commands using `sys.executable` from the running controller. | Maintainer |
| Failure classification is regex-based. | Auth, network, and command failures can be misclassified. | Keep attempts bounded, record evidence, and park uncertain blockers instead of broad recovery. | Maintainer |
| Privacy scan misses secrets. | Private data can ship in releases. | Treat privacy scan as a gate, not a complete secret scanner; review manifests and tracked files manually. | Maintainer |

## Release Gates

Before publishing or reinstalling a release candidate:

1. Run `python scripts/autonomous_dev_selftest.py`.
2. Run `python scripts/autonomous_dev.py doctor`.
3. Run `python scripts/autonomous_dev.py privacy-scan --path . --fail`.
4. Review `.codex-plugin/plugin.json`, `README.md`, `docs/`, and `skills/`.
5. Confirm no `.codex-autonomous/`, logs, caches, local paths, credentials, or browser profiles are tracked.

## Backlog

- Add a stronger command verifier that detects project test commands from package manifests.
- Add a dry-run mode for `new-project` and `activate`.
- Improve failure classification with structured Codex JSON events when available.
- Add stale lock detection and better active-process attribution.
- Add a release checklist command that runs all gates and prints a single pass/fail report.
