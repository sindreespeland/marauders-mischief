# marauders-mischief

> An AI-native dev harness. Solemnly swear you're up to no good.

A versioned, harness-agnostic development framework for AI-native software engineering. Size-adaptive sessions, multi-agent quality gates, persistent context across sessions.

**Status:** Pre-release. v0.1.0 in development.

## Install

```bash
pipx install marauders-mischief
```

## Quickstart

```bash
cd my-new-project
mar init
```

This scaffolds the harness into your repo: `.brain/` curated context, `.claude/` agents and commands, `ops/` memory pipeline and workflow scripts, plus a project `CLAUDE.md`.

## Commands

| Command | Purpose |
|---|---|
| `mar init` | Scaffold a new repo with the harness installed |
| `mar update` | Pull the latest framework version and apply updates |
| `mar status` | Show installed version and local drift |
| `mar doctor` | Verify harness install integrity |

## Documentation

Full docs are a work in progress. See [docs/](docs/) once populated.

## License

MIT — see [LICENSE](LICENSE).
