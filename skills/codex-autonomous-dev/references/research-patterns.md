# Research Patterns

Use these patterns when designing autonomous Codex runs.

Last reviewed: 2026-07-05.

## Coding-Agent Projects

Signals from current high-star and fast-rising projects:

- `browser-use/browser-use`: make web interaction explicit and inspectable for agents.
- `All-Hands-AI/OpenHands`: use an agent workspace, terminal/browser/tools, and task-level state.
- `cline/cline`: expose the same engine through extension, CLI, SDK, and visible event streams; keep
  project rules close to the repo.
- `aider-AI/aider`: keep Git diffs central and work in small reviewable changes.
- `SWE-agent/SWE-agent`: convert issues into executable repair loops with tests.
- `RooCodeInc/Roo-Code`: model multi-agent development as role-specific work lanes and portable
  agent skills.
- `iOfficeAI/AionUi`: keep 24/7 local coworking around existing CLIs instead of replacing them.
- `composiohq/composio`: treat auth/tool discovery as first-class infrastructure.
- `MetaGPT` and `ChatDev`: split product, architecture, implementation, test, and review roles.

## Durable Workflow Projects

Signals from durable execution projects:

- `temporalio/temporal`: separate workflow state from activity execution; retry activities, not whole
  missions; use event history as the recovery source of truth.
- `conductor-oss/conductor`: use event-driven task state and visible queues.
- `triggerdotdev/trigger.dev`: make background tasks observable and resumable.
- `hatchet-dev/hatchet`: support durable workflows, queues, retries, and AI-agent jobs.
- `inngest/inngest`: model work as stateful steps.
- `dbos-inc/dbos-transact-ts`: make the database/state store the recovery source of truth.
- `restatedev/restate`: design for infrastructure faults as normal events.
- `vercel/workflow`: prefer durable, observable TypeScript/agent workflows.
- `Prefect`: model tasks as retryable/cacheable units and use explicit concurrency limits.
- `GitHub Actions`: use concurrency groups and retention windows for logs/artifacts.
- `Docker`: use storage-aware pruning and garbage collection instead of unbounded cache growth.

## Design Conclusions

- Store queue state on disk before invoking an agent.
- Run one task per branch/worktree.
- Keep task prompts deterministic and include current repo state.
- Classify failures and only retry retryable categories.
- Treat auth blockers as parked tasks with exact required action.
- Verify after each task before moving to the next task.
- Make status readable from files so a fresh Codex session can resume.
- Keep automation wrappers outside project-specific business logic.
- Use conservative concurrency by default; parallelism should be opt-in and resource-aware.
- Use bounded retention for run logs, artifacts, caches, and handoff files.
- Use a privacy scan before publishing any plugin package or public repo update.

## Source URLs

- OpenHands: https://github.com/All-Hands-AI/OpenHands
- Cline: https://github.com/cline/cline
- Roo Code: https://github.com/RooCodeInc/Roo-Code
- Temporal docs: https://docs.temporal.io/
- Prefect tasks: https://docs.prefect.io/v3/concepts/tasks
- Prefect concurrency limits: https://docs.prefect.io/v3/concepts/tag-based-concurrency-limits
- GitHub Actions concurrency: https://docs.github.com/en/actions/concepts/workflows-and-actions/concurrency
- GitHub Actions artifact/log retention: https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts
- Docker build cache garbage collection: https://docs.docker.com/build/cache/garbage-collection/
