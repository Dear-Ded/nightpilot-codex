# Release Checklist

Use this checklist before publishing NightPilot updates.

## Required Gates

- Run controller self-tests.
- Run `privacy-scan --path <publish-dir> --fail`.
- Run `doctor` from the publish source root and a normal project root. `doctor` must not create
  `.codex-autonomous/` in the publish tree.
- Confirm the package contains source, docs, assets, plugin manifest, and skill files only.
- Confirm the package does not contain `.codex-autonomous/`, logs, caches, browser profiles,
  screenshots, local state, secrets, tokens, private project names, or absolute machine paths.
- Confirm README and docs describe honest boundaries.
- Confirm README first screen includes a clear H1, one-sentence product description, Quickstart
  link, Chinese link, and native integration link.
- Confirm `.codex-plugin/plugin.json` has useful keywords for Codex, NightPilot, unattended
  development, goal mode, worktrees, retries, context handoff, and resource guards.
- Confirm `docs/DISCOVERY.md` is current and GitHub About/topics are updated after push.
- Confirm network failure handling says retry/backoff/park only, with no OS network rewrite,
  Codex restart/reinstall, or Codex reimplementation.
- Confirm the one-sentence old conversation invocation is short and non-technical.
- Confirm the plugin remains lightweight: no required database, daemon, queue server, or heavy
  dependency.

## Suggested Commands

```powershell
python scripts/autonomous_dev.py release-check --path . --fail
git status --short
git diff --stat
```

## Package Policy

Publish only intentional project files:

- `.codex-plugin/`
- `assets/`
- `docs/`
- `scripts/`
- `skills/`
- top-level repository docs and license files

Do not publish runtime state or local experiment output.
