# Repository Discovery

Use this checklist when publishing or updating the GitHub repository so people can find NightPilot
through GitHub search, Codex plugin search, and general web search.

## Recommended GitHub About

Description:

```text
Codex-native long-running unattended development enhancer for overnight coding, goal mode, retries, handoffs, worktrees, and resource guards.
```

Website:

```text
https://github.com/Dear-Ded/nightpilot-codex
```

## Recommended GitHub Topics

GitHub topics are not stored in the repository by default; set them in the repository sidebar or
with GitHub tooling after publishing.

```text
codex
openai-codex
codex-plugin
codex-skill
codex-cli
ai-coding-agent
autonomous-coding
unattended-coding
unattended-development
overnight-coding
goal-mode
nightpilot
long-running-agent
workflow-automation
context-handoff
worktree-isolation
retry
resource-guard
```

## Search Phrases To Cover Naturally

These phrases should appear in README, docs, plugin metadata, or examples:

- Codex long-running unattended development
- Codex overnight coding
- Codex goal mode workflow
- Codex full-auto project takeover
- Codex context handoff
- Codex network retry and auth blocker parking
- Codex worktree isolation
- Codex resource guard
- Codex native plugin for unattended coding
- 夜航员 Codex 无人开发
- Codex 全自动无人开发
- Codex 长时间托管任务

## Native Integration Message

Keep this message consistent across public materials:

```text
NightPilot augments Codex. It is not a standalone agent, daemon, scheduler, or replacement runtime.
It prefers Codex-native mechanisms such as codex exec, codex review, codex sandbox, MCP/plugin
tooling, and Codex thread/sub-agent primitives.
```

## Release Visibility Checklist

- README starts with a clear H1 and one-sentence product description.
- README includes English and Chinese activation examples.
- Plugin manifest keywords include Codex, NightPilot, unattended coding, goal mode, worktrees,
  retries, context handoff, and resource guard terms.
- `docs/QUICKSTART.md` is linked from the README first screen.
- `docs/CODEX_NATIVE_INTEGRATION.md` explains that NightPilot calls Codex-native mechanisms first.
- `docs/PROJECT_MANAGEMENT.md` shows active risk and release gates.
- `scripts/autonomous_dev.py release-check --path . --fail` passes.
- `scripts/autonomous_dev.py privacy-scan --path . --fail` passes.
- GitHub topics are updated after pushing.
