# Contributing

NightPilot is small by design. Contributions should keep the workflow local, inspectable, and recoverable.

## Good Contributions

- Better failure classification.
- Safer worktree behavior.
- Clearer status output.
- More portable installation paths.
- Tests for command normalization and verification policy.
- Documentation that explains limits honestly.

## Development Loop

Run self-tests:

```powershell
python scripts/autonomous_dev_selftest.py
```

If Codex plugin and skill validators are available, run:

```powershell
python <path-to-plugin-creator>\scripts\validate_plugin.py .
python <path-to-skill-creator>\scripts\quick_validate.py skills\codex-autonomous-dev
```

## Style

- Prefer deterministic controller behavior over large prompt-only changes.
- Keep public docs free of personal machine paths.
- Do not add credentials, browser profiles, runtime logs, or generated caches.
- Do not mark implementation tasks verified without evidence.
- Keep destructive operations behind explicit user intent.

## Pull Requests

Please include:

- a short problem statement;
- the behavior change;
- verification commands and results;
- any compatibility impact for existing `.codex-autonomous` state.
