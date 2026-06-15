---
description: List all active and recently archived sessions.
---

Show active and recent sessions.

## Active

Glob `sessions/active/*/session.md`. For each, read frontmatter and output:

```
<session-id>
  size: <size> | kind: <kind>
  status: <status>
  current: <phase>/<stage>
  started: <date>
  last activity: <date>
```

## Recently archived (last 5)

Glob `sessions/archive/*/session.md`. Read frontmatter. Sort by `last_activity` descending. Take top 5.

```
<session-id>  (archived)
  final size: <size> | kind: <kind>
  ended: <date>
```

## Pointer

Run `bash ops/workflow/scripts/current-session.sh`. On success, show "Active session (this working tree): <id>". On failure, show "No active session in this working tree." One active session per tree — parallel sessions live in separate git worktrees, each with its own pointer, so there is nothing else to list here.

Keep output compact. Skim-friendly, not verbose.
