# Secret Radar

A local store for personal notes and secret keys, sorted by group. AI agents read it with the `kb` command; you browse and edit it on a web page.

- **Notes**: Markdown files, one per group, in `knowledge/` (not in git).
- **Secrets**: in the GNOME keyring, encrypted. `[secret: group/name]` in a note points to one.
- **Project secrets**: read live from `.env`, `auth.json` and `env.php` of the projects in `~/Working` and `~/Downloads`, never copied (`env.php` in `~/Working` only).

Python standard library and plain HTML/JS: nothing to build.

## Set up

Requires Linux with a GNOME keyring, systemd, and Python 3 with `gi` and libsecret (`sudo apt install python3-gi gir1.2-secret-1`). `php` is needed only to read `env.php`.

```bash
git clone git@github.com:makotokimura96/secret-radar.git ~/Working/secret-radar
cd ~/Working/secret-radar
mkdir -m 700 knowledge
ln -s "$PWD/kb" ~/.local/bin/kb
systemctl --user enable --now "$PWD/secret-radar.service"   # starts at every boot
kb ui                                                       # once per browser, then use http://127.0.0.1:7788/
```

## Commands

Run `kb` without arguments for the list. The main one for agents gives a secret to a command without printing it:

```bash
kb run TOKEN=group/name -- sh -c 'curl -H "Authorization: Bearer $TOKEN" https://example.com'
```

## Use with AI agents

`skills/kb/SKILL.md` teaches an agent when and how to use `kb`. Link it once:

```bash
mkdir -p ~/.claude/skills ~/.agents/skills
ln -s "$PWD/skills/kb" ~/.claude/skills/kb   # Claude Code
ln -s "$PWD/skills/kb" ~/.agents/skills/kb   # Antigravity CLI (agy)
```

Then ask as usual, with no command to type: "is my Cloudflare token still valid?", "how did I fix the Magento reindex error last time?". The agent:

1. runs `kb search cloudflare`, which shows notes and secret **names** only;
2. reads the note lines it needs;
3. runs `kb run T=group/name -- <command>`, so the command gets the value and the conversation does not.

The skill also tells it to ask before using production secrets, never to write a secret in a note, code or commit, and to add or delete secrets only when you ask. These are instructions, not a lock: an agent running as you can still read every secret. To save something new, say "save this in kb".

## Back up

```bash
kb backup                  # ~/backup/secret-radar-<date>.gpg
kb backup /media/me/usb    # or straight to another disk
kb restore <file>          # adds what is missing, never overwrites
```

The file holds the notes and the stored secrets, encrypted with a passphrase you choose. **Without the passphrase nobody can open it**, so keep it somewhere other than this computer, and keep a copy of the file there too. Project secrets (`.env`...) are not included. `gpg --decrypt <file>` reads a backup without Secret Radar.

## Security

- The server listens on 127.0.0.1 only. Every data request needs the token in `.ui-token` (created on first start, mode 600), which `kb ui` hands to the browser.
- Anyone using your unlocked session can read the secrets, and so can any program running as you.
- Edits and deletions cannot be undone: only a backup brings them back.

## Test

```bash
/usr/bin/python3 test_kb.py
```
