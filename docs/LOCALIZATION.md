# Localization

NightPilot supports language-specific reading paths from the repository homepage.

## Current Languages

| Language | File |
| --- | --- |
| English | [`README.md`](../README.md) |
| 简体中文 | [`README.zh-CN.md`](../README.zh-CN.md) |

## Homepage Pattern

Each top-level README should include the same language selector near the top:

```html
<p align="center">
  <strong>Language</strong>
  <br>
  <a href="README.md">English</a>
  ·
  <a href="README.zh-CN.md">简体中文</a>
</p>
```

For future translations, add another link to every top-level README.

## Naming Convention

Use BCP 47-style suffixes:

- `README.zh-CN.md`
- `README.ja.md`
- `README.ko.md`
- `README.es.md`

Keep the root `README.md` as the default English landing page for GitHub discovery.

## Translation Rules

- Keep feature claims identical across languages.
- Keep command examples technically equivalent.
- Do not translate command names, paths, config keys, status values, or plugin ids.
- Keep the honest boundaries section in every language.
- Prefer human-readable product language over literal machine translation.
