# File classes

Every file shipped by `mar` belongs to one of three classes. The class determines how `mar init` writes the file and how `mar update` reconciles it later.

## framework

Owned by mar. Updated wholesale when `mar update` runs.

- **Examples:** agent prompts (`.claude/agents/*.md`), slash commands (`.claude/commands/mar/*.md`), memory pipeline scripts (`ops/memory/scripts/*.py`), scope hook (`ops/workflow/scripts/scope-hook.py`)
- **Behavior on init:** copied from the framework
- **Behavior on update:** hash-compared against the lockfile. If unchanged locally, overwrite. If user-edited, halt and prompt (keep local / accept theirs / save as `.framework-conflict`)
- **Rule of thumb:** anything that defines _how the framework works_ is framework class

## scaffolded

Created once at init. User owns thereafter; `mar update` never touches these.

- **Examples:** `.brain/CONTEXT.md`, `.brain/STATE.md`, `.brain/STACK.md`, `.brain/DECISIONS.md`, `.brain/RISKS.md`, project `CLAUDE.md`
- **Behavior on init:** copied from a template (optionally Jinja-rendered with project metadata)
- **Behavior on update:** ignored — user content is sacred
- **Rule of thumb:** anything that contains _project-specific content_ is scaffolded class

## merged

mar owns specific keys; the user owns everything else in the same file. On update, mar reconciles only its owned keys.

- **Examples:** `.claude/settings.json` (mar owns its hook entries), `.gitignore` (mar appends its known entries)
- **Behavior on init:** merged with the existing file if present; written fresh if absent
- **Behavior on update:** mar's owned keys are replaced with the new version; user-added keys are untouched
- **Rule of thumb:** anything that mixes _framework wiring_ with _user config_ is merged class

## Choosing a class

| Question | Class |
|---|---|
| Does this file define framework behavior? | framework |
| Does this file capture project-specific content? | scaffolded |
| Does this file mix framework wiring with user config? | merged |

## Renderers

Independent of class, each file specifies a renderer:

- `copy` (default): byte-for-byte copy from source to target
- `jinja`: rendered through Jinja2 with init-time context (project name, slug, target adapter)

A scaffolded file with the Jinja renderer is the typical pattern for the project `CLAUDE.md` — substitute project metadata once at init, then hand ownership to the user.

## Manifest schema

The full manifest lives in `framework/manifest.yaml`. Each entry:

```yaml
- source: agents/research-agent.md     # path within framework/
  target: .claude/agents/research-agent.md  # path in consumer repo
  class: framework                     # framework | scaffolded | merged
  renderer: copy                       # copy | jinja (default: copy)
  merge: claude_settings               # required when class=merged
```

The `merge` field names a strategy implemented in `src/mar/merge.py`. See that file for the registered strategies (`claude_settings`, `gitignore_append`, etc.).
