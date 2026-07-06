# NightPilot Requirements Lock

This document is the source-of-truth for the current NightPilot / codex-autonomous-dev refactor.
Do not let later conversation context, implementation details, or naming discussions change these
requirements unless the project owner explicitly asks to revise this file.

## Product Definition

NightPilot is a lightweight Codex autonomy layer for long-running unattended development.
It does not replace or bypass Codex internals. It improves Codex runs by arranging the workflow
around Codex's existing permission, sandbox, tool, thread, goal, and execution mechanics.

NightPilot is Codex-coupled by design. It must be activated from a Codex conversation, Codex CLI
session, or explicit user-started Codex project context. The controller may keep local state and
run Codex child processes, but it is not an independent agent, daemon, scheduler, or replacement
runtime that starts or decides work outside a Codex-hosted workflow.

The product promise is: after activation, a user can leave the machine running for long development
sessions with far fewer interruptions, durable recovery from ordinary failures, clearer task
state, and safer resource use.

## Non-Negotiable Direction

1. Keep it lightweight. No heavy resident daemon, no large framework dependency, no database
   requirement, and no long-lived process unless the user explicitly starts the run loop.
2. Work with original Codex behavior instead of pretending to alter Codex's bottom layer.
3. Prefer skill-first behavior because old Codex conversations can be guided by a sentence.
   Plugin packaging is still required for distribution, but the reusable behavior must live in
   the skill and controller.
4. Treat `.codex-autonomous/` files as durable state, not the chat context.
5. Support existing projects and old conversations. A user should be able to say one clear
   invocation sentence and get the workflow to inspect, harden, adopt, and continue.
6. Old-conversation takeover must be low-friction. Activation should not require users to copy
   long technical command blocks, locate plugin internals, understand Codex config, or manually
   prepare project state.
7. Default to aggressive but safe autonomy: solve local problems directly, but do not perform
   destructive deletes/resets, payments, credential entry, external account authorization,
   publishing, or irreversible production changes without explicit user intent.
8. Do not sacrifice device stability for longer runtime. Resource pressure must pause or reduce
   work instead of driving memory, disk, or process counts into failure.
9. Publication must be clean. No local usernames, absolute machine paths, private project names,
   logs, state files, screenshots, caches, credentials, tokens, browser profiles, run artifacts,
   or personal marketplace cache paths may be shipped to GitHub.
10. Network recovery must stay boring and bounded. Network interruption must never cause the
    workflow to rewrite OS network settings, edit DNS/proxy/firewall/router config, restart or
    reopen the parent Codex app, reinstall Codex, create a replacement Codex, or rewrite Codex.
11. Codex coupling is mandatory. NightPilot may extend a user-started Codex workflow, but it must
    not become a standalone automation service that initiates product work without a Codex host
    context and an explicit project goal.
12. One project must have one NightPilot state owner by default. Multiple controller loops or
    implementation workers must not race the same `.codex-autonomous/state.json`. Parallel work is
    allowed only as explicit, isolated handoff/scouting/review lanes that do not mutate the main
    queue unless a single owner imports the result.
13. Codex-native mechanisms come first. NightPilot must call or guide Codex `exec`, `resume`,
    `review`, `sandbox`, MCP/plugin, thread/fork/handoff, and multi-agent mechanisms where they are
    available instead of reimplementing those capabilities locally.

## Required Capabilities

### 1. Codex Coupling and Host Boundary

- Activation must be tied to a Codex conversation, Codex CLI execution, or explicit user-started
  project context.
- State files may outlive the chat, but new work must still be resumed through Codex or a
  user-started controller command for that project.
- Worker prompts must state that the worker is a Codex implementation worker operating inside a
  NightPilot-managed Codex workflow.
- The controller must not install itself as a resident daemon, auto-start service, external
  scheduler, or independent agent runtime by default.
- Status and handoff output must make the host relationship clear: NightPilot augments Codex and
  cannot act outside Codex/account/tool permissions.
- The controller must detect and report available Codex-native capabilities through `doctor` and
  `audit-permissions`.

### 2. Codex Native Integration

- Use `codex exec` for non-interactive implementation workers.
- Use `codex exec resume` or `codex resume` for existing Codex session continuation where possible.
- Use `codex review` or `codex exec review` for review lanes instead of custom review logic.
- Use `codex sandbox` and Codex sandbox/approval configuration instead of custom sandboxing.
- Use Codex MCP/plugin mechanisms for external tools and connector auth instead of duplicating
  connector handling.
- Use Codex thread/fork/handoff and multi-agent primitives when the active host exposes them; do
  not create an independent thread/sub-agent scheduler.
- Keep NightPilot-owned code limited to lightweight queue state, single-owner locking, retry
  classification, resource/cache guards, context handoffs, policy drift detection, and retention.

### 3. Trigger and Old-Conversation Takeover

- Trigger on broad Chinese and English long-running development phrases, including:
  `夜航员`, `NightPilot`, `$codex-autonomous-dev`, `codex-autonomous-dev`, `全自动`,
  `无人开发`, `长时间`, `目标模式`, `长期运行`, `撒手不管`, `睡觉也能跑`, `不要一直申请权限`,
  `网络波动不中断`, `老工作流`, `接管当前项目`, `overnight`, `hands-off`, `full-auto`,
  `goal mode`, and close variants.
- Provide a short one-sentence invocation that works in old conversations when the skill is
  available or when the controller path is mentioned.
- Keep the old-conversation invocation short enough for non-technical users:
  it should include only the product name, desired goal, and "take over this project".
- If the plugin/skill is not auto-loaded, the invocation should still contain enough fallback
  wording for Codex to find the installed controller without the user opening folders manually.
- The controller must support an `activate`-style single command or equivalent low-cost path that
  runs init, hardening, adoption, audit, and optional loop start in the right order.
- Do not stop at explanation after trigger. Inspect the project, initialize state, harden policy,
  adopt the goal, audit permissions, then run or prepare the loop according to the user's intent.

### 4. Permission and Authorization Handling

- Run `harden-project` for the current project and `harden-global` for future Codex sessions when
  the user asks for reusable unattended behavior.
- Make child Codex commands use non-interactive approval settings where Codex supports them.
- Clearly report that already-running parent Codex sessions may keep their original approval policy.
- Treat real OAuth/login/payment/secret/account authorization as a parked blocker, not as something
  to bypass.
- Continue independent tasks after parking an authorization blocker.

### 5. Network Resilience

- Classify DNS, timeout, rate limit, connection reset, and package registry failures as retryable
  when safe.
- Use bounded exponential backoff with jitter.
- Retry activities or tasks, not the whole mission.
- Record retry evidence and final classification in `.codex-autonomous/state.json`.
- Do not "fix" transient network problems by changing machine network configuration.
- Do not restart, reinstall, recreate, or reimplement Codex as a network recovery strategy.
- If the failure requires external connectivity or account access, park the affected task with an
  exact blocker and continue independent local tasks.

### 6. Long Context Management

- Log important requirements, decisions, blockers, verification evidence, and next actions.
- Compact context after major requirement changes, long runs, or noisy failures.
- Make a fresh Codex session able to resume from state files without trusting the old chat.
- Export handoff packages for old workflow continuation.

### 7. Task Planning and Goal Mode Fit

- Convert vague product goals into a durable goal plus small queued tasks.
- Keep a visible task state machine: `ready`, `running`, `retry_wait`, `blocked_auth`,
  `blocked_network`, `blocked_worktree`, `needs_verification`, `verified`, and `failed`.
- Keep implementation tasks narrow enough to be verified.
- Prefer Codex goal mode semantics when available: durable goal, statusable progress, and
  resumable execution.

### 8. Branch, Worktree, and Sub-Agent Strategy

- Prefer one branch/worktree per implementation task for Git repositories.
- Avoid changing the primary working tree when worktree isolation is available.
- Use one implementation worker at a time by default. Role-specific workers/sub-agents may be used
  for scouting, review, verification, and release hygiene only when their ownership and stop
  conditions are explicit.
- Parallel workers must not share write ownership of the same task queue, state file, worktree, or
  branch. A single NightPilot controller remains the state owner.
- Keep sub-agent prompts narrow, with explicit stop conditions and verification commands.

### 9. Device Performance Boundaries

- Detect or estimate memory, disk, and process pressure before starting long loops and between
  tasks.
- Keep concurrency conservative by default.
- Pause, compact, cleanup old run artifacts, or reduce scope when resource pressure is high.
- Provide retention limits for logs, run outputs, caches, and handoff files.
- Do not create large uncontrolled logs, caches, screenshots, or repeated project copies.

### 10. Beginner Developer Experience

- Use plain-language status: current goal, what is running, what is blocked, what needs user
  action, what can continue unattended.
- Avoid asking the user for technical field names or implementation details when the project can
  be inspected.
- Ask only for decisions that cannot be safely inferred: account login, payment, destructive
  change, secret entry, publishing, or irreversible production action.
- Provide a compact "sleep-ready" report before long unattended runs.

### 11. Packaging and Reinstallation

- Package as a Codex plugin containing a reusable skill plus controller scripts.
- Keep user-level skill fallback working because it is the most direct path for old conversations.
- After changes, reinstall locally so the active machine uses the updated skill/plugin.
- Fix encoding so Chinese trigger phrases and README text are readable.

### 12. Documentation and GitHub Release

- README must describe the product honestly: NightPilot reduces and routes interruptions; it does
  not bypass Codex internals or real external authorization.
- README should be polished, visually clear, and support multilingual reading.
- Docs must include: quick start, old-conversation invocation, boundaries, architecture, resource
  policy, failure classification, and troubleshooting.
- Release workflow must include a privacy scan and package manifest review before publishing.
- Public docs must use generic paths such as `<project>` and `~/.codex/...`, not this machine's
  absolute paths or private project directory names.

## Mature Project Patterns To Borrow

- Durable state and retry discipline from Temporal, Prefect, Inngest, Trigger.dev, Hatchet, Restate,
  DBOS, and GitHub Actions.
- Agent workspace, observable tool history, and task state from OpenHands, Cline, Roo Code,
  SWE-agent, Aider, browser-use, and similar coding-agent projects.
- Resource and cleanup discipline from Docker, Kubernetes, GitHub Actions cache/retention patterns,
  and mature local-agent runners.

Borrow patterns, not weight. NightPilot should use files, JSON state, subprocess control, and Codex
configuration before adding new services or dependencies.

## Acceptance Checklist

- `SKILL.md` has readable Chinese and English triggers.
- Product docs, controller config, and worker prompts explicitly state Codex-coupled operation.
- Native Codex capabilities are documented and reported by `doctor`/`audit-permissions`.
- One-sentence invocation is present, short, and usable in old conversations.
- `audit-permissions` honestly reports current project, global config, parent-session limitation,
  queue status, and active controller/Codex processes.
- `doctor` checks encoding, config, state, resource guard, queue health, and stale locks.
- Retry and blocker classification are implemented and visible in state.
- Context compaction and handoff commands work without relying on chat memory.
- Resource limits and retention cleanup exist and are conservative by default.
- Branch/worktree strategy is documented and used when safe.
- Self-tests cover trigger text, permission hardening, state transitions, retry classification,
  context handoff, resource guard, and retention cleanup.
- Worker prompts contain explicit anti-hallucination recovery guardrails for network failures and
  Codex parent-process boundaries.
- Local reinstall is completed after implementation.
- Publication privacy scan proves no local private paths, usernames, state files, logs, caches, or
  secrets are included.
- GitHub package/README/docs are updated after local verification.

## Explicit Non-Goals

- Do not claim to bypass real authorization, login, payment, CAPTCHA, secret entry, or external
  account permission.
- Do not position NightPilot as an independent agent, daemon, scheduler, or Codex replacement.
- Do not claim to change an already-running parent Codex session's approval policy.
- Do not run unbounded parallel agents.
- Do not add a heavy database, queue server, browser daemon, or background service by default.
- Do not hide blocked state from the user; park it and continue safe independent work.
- Do not mark implementation work complete without verification evidence.
