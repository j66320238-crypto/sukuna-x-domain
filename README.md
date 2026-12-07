# Sukuna-X Domain

**A modular Telegram userbot with a plugin-based architecture, interactive help menu, account management, moderation tools, media utilities, and optional automation.**

> This project was supplied as a ZIP archive. Existing commands and plugins have been kept. Review every plugin and comply with Telegram's Terms of Service and local law before using or publishing this software. Never use automation to harass users, send unsolicited messages, or evade platform restrictions.

## Highlights

- Plugin discovery from `plugins/` at startup
- Interactive `.menu` and searchable `.help`
- Local diagnostics: `.doctor`, `.plugcheck`, `.datausage`, `.healthcheck`, and `.version`
- Group moderation, account utilities, media tools, and optional integrations
- Local Windows setup scripts and Termux/Linux shell scripts
- Offline test suite under `tests/`

The project has many legacy plugins. Their replies and help text are not all translated yet; the new diagnostics, setup guides, and GitHub documentation are in English. Existing plugin functionality and command names have not been removed.

## Quick start — Windows

1. Install Python 3.10 or newer.
2. Open PowerShell in this folder and run:

   ```powershell
   .\setup-windows.ps1
   .\start-windows.bat
   ```

3. On first run, enter your Telegram API ID/hash from [my.telegram.org](https://my.telegram.org) and complete the login prompt.

## Quick start — Linux / Termux

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python userbot.py
```

Termux users can also review `termux-setup.sh`. Avoid running scripts as root unless you understand why it is required.

## Test

Install the project dependencies and pytest, then run:

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q
```

Tests use local fakes and should not require a Telegram login. Do not run the live self-test against chats or accounts you do not own.

## Project layout

```text
core/       shared configuration, safety, account, storage, UI, and client code
plugins/    feature modules, loaded automatically
tests/      offline regression tests
.github/    continuous integration
```

Runtime state (`data/`, `safety_data.json`, and plugin state JSON files), accounts, sessions, caches, and logs are local-only and ignored by Git. **Never commit session files, API hashes, bot tokens, `.env` files, or private user data.**

## Documentation

- `START-HERE.md` — setup, first-run checklist, and troubleshooting
- `COMMANDS-LIST.txt` — English command overview
- `BOTCONTROLLER_COMMANDS.txt` — existing BotController reference
- `MAINTENANCE-NOTES.md` — changes made to this delivery
- `SECURITY.md` — security and credential handling
- `PUBLISHING-CHECKLIST.md` — rights, secrets, and release review
- `CONTRIBUTING.md` — contribution and test guidance
- `docs/legacy/` — preserved copies of the original language-mixed guides

## Security and publishing

This repository does not currently include a license. Confirm that you own or have permission to redistribute the supplied code and choose an appropriate license before making the repository public. See `SECURITY.md` before reporting a vulnerability.

The software can perform actions on Telegram accounts and chats. Use a dedicated test account and private test chat first. You are responsible for access control, credentials, consent, and compliance with Telegram policies.
