---
name: kb
description: Secret Radar, the user's personal knowledge base and secret store, by group (projects, magento, server, git, database, ai-tools...). Use when a task needs a credential, API key, token, login or server access the user already has, or when the user asks about their notes, past commands or how one of their projects or clients is set up (server, access, deploy, local environment).
---

# kb

- `kb ls`: groups. `kb ls <group>`: its note file and secret names (never values).
- `kb search <text>`: search the notes and the secret names. Then read only the lines you need from `~/Working/secret-radar/knowledge/<group>.md`.
- `kb run NAME=group/name -- <command>`: run a command with a secret in an env var. The command must read `$NAME` itself: `kb run T=ai-tools/x -- sh -c 'curl -H "Authorization: Bearer $T" https://...'`.
- `kb get group/name`: prints the value.
- `kb set group/name`: value on stdin. `kb rm group/name`: delete.
- `kb ui`: opens the user's web page to browse, add, edit and delete (http://127.0.0.1:7788/, always running as the systemd user service `secret-radar`). It is for the user: do not read secrets through it, use the commands above.
- `kb backup`, `kb restore <file>`: encrypted backup. They ask the user for a passphrase in a window: tell the user to run them, and never ask for the passphrase.

`[secret: group/name]` in a note marks a value kept in the store. Some entries are several lines (host, user, password together): these need `kb get`.
Names with a colon (`everlevel/.env:DATABASE_URL`) are read live from the project file; change them there.

## Rules

- Prefer `kb run`: whatever `kb get` prints stays in the conversation and its logs. Use `kb get` only when the user asks for the value or `run` cannot work, and do not repeat the value in your reply.
- Never write a secret value in a note, a file in a repo, a commit, a comment or a memory. A new secret goes in with `kb set`, and the note gets `[secret: group/name]`.
- Production and live credentials (names with `prod` or `live`): having the secret is not permission to use it. Ask the user first.
- `old-*` groups are from former jobs: use them only if the user names them.
- Run `kb set` or `kb rm` only when the user asks.
- New knowledge: add it to the matching `knowledge/<group>.md` under a `## YYYY-MM-DD` heading.
