# Codex Native Integration

NightPilot should look like a native Codex enhancement: call Codex mechanisms first, and only keep
small local shims where Codex does not provide durable unattended behavior.

## Native Capabilities To Prefer

| Need | Prefer Codex Native Mechanism | NightPilot Responsibility |
| --- | --- | --- |
| Non-interactive implementation | `codex exec --json -` | Build narrow task prompts, pass stdin, classify failures, record evidence. |
| Resume an existing agent session | `codex resume`, `codex exec resume` | Record which task/session needs resume; do not invent a separate session store. |
| Review changes | `codex review --uncommitted`, `codex exec review` | Decide when review is required and store review evidence. |
| Thread branching | Codex app `fork_thread` and `handoff_thread` tools | Use only when the user wants background/thread work; keep one state owner. |
| Sub-agent work | Codex multi-agent tools | Use bounded scout/review/verification roles; do not make sub-agents parallel queue owners. |
| Sandboxed command execution | `codex sandbox`, Codex sandbox/approval config | Choose the least permissive usable mode; avoid building a custom sandbox. |
| Tool discovery and external connectors | Codex MCP and plugin mechanisms | Detect and document availability; do not duplicate connector auth/tooling. |
| Installation/config diagnostics | `codex doctor --json` | Parse the result into readiness, blocker, and recommendation fields. |
| Feature flags | `codex features list` | Report available features; do not hard-code unsupported behavior. |
| Git isolation | Codex worktrees/thread handoff plus Git worktrees | Keep task isolation and avoid primary-tree collisions. |

## Local Shims NightPilot Still Owns

- `.codex-autonomous/state.json` as a lightweight durable queue and blocker ledger.
- Project-level controller lock to prevent multiple queue owners.
- Bounded retry classification for network/auth/timeout/worktree failures.
- Resource and cache guard snapshots before and between tasks.
- Context compaction, recall, and handoff packages for long conversations.
- Policy drift detection for standalone-agent drift, Codex replacement attempts, network rewrites,
  unsafe publishing/payment/credential actions, and shared-state parallelism.
- Retention cleanup for logs, run records, npm cache, and handoffs.

## Native-First Rules

- Do not reimplement Codex threads. Use Codex thread/fork/handoff tools when thread work is needed.
- Do not reimplement Codex review. Use `codex review` for review lanes when available.
- Do not reimplement Codex sandboxing. Use Codex sandbox and approval policies where available.
- Do not reimplement connector login or MCP auth. Treat missing auth as a parked blocker.
- Do not run sub-agents as independent NightPilot owners. They are Codex-native sidecars with
  bounded roles and isolated work scopes.
- Keep NightPilot stateless enough to be inspectable: JSON files, short logs, one lock file, no
  daemon, no database.

## Current Local Evidence

The local Codex installation exposes these relevant commands:

- `codex exec`
- `codex exec resume`
- `codex exec review`
- `codex review`
- `codex mcp`
- `codex plugin`
- `codex sandbox`
- `codex doctor --json`
- `codex features list`
- `codex resume`
- `codex fork`

The Codex desktop/tool environment also exposes thread and multi-agent primitives when the active
host provides them. NightPilot must treat those as host capabilities, not as APIs it owns.
