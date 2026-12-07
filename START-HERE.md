# Start Here

## 1. Requirements

- Python 3.10 or newer
- Telegram API ID and API hash from [my.telegram.org](https://my.telegram.org)
- A test Telegram account and private test chat are strongly recommended

## 2. Windows

Run PowerShell from the project folder:

```powershell
.\setup-windows.ps1
.\start-windows.bat
```

The setup script creates a local `.venv` if needed and installs `requirements.txt`. It does not remove project files. On first launch, follow the prompts to configure credentials and authenticate.

## 3. Linux / Termux

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python userbot.py
```

For Termux-specific package setup, see `termux-setup.sh` and inspect it before running.

## 4. First-run checklist

1. Keep `data/` private; it can contain account credentials and Telegram sessions.
2. Do not share session files, API hashes, bot tokens, or logs that contain personal information.
3. In Telegram, use `.doctor` to check setup and optional dependencies without displaying credential values.
4. Use `.healthcheck` for a shorter runtime check and `.datausage` for local data size (without file names).
5. Use `.version` to show the app, Python, and Telethon versions.
6. Use `.help` and `.menu` to browse the commands currently loaded by the bot.

## 5. Test

```bash
python -m pip install pytest
python -m pytest -q
```

The tests use offline fakes. Avoid running `selftest.py` against real chats unless you fully understand its actions and are using an account and chat you control.

## 6. Troubleshooting

- **`No module named telethon`** — activate `.venv`, then install `requirements.txt`.
- **`tgcrypto` is optional** — it is not installed by default because some systems need a native compiler. The bot runs without it; install it separately only if a compatible wheel is available.
- **A command is missing** — restart the client and inspect startup logs for plugin load failures.
- **`.update` is unavailable** — this supplied ZIP is not a Git checkout; download a reviewed release or configure a Git remote before using Git-based updates.
- **Authentication/session issue** — do not post session files or credentials in issue reports. Re-authenticate only after backing up any data you need.

## 7. Project structure

- `core/` — shared runtime, storage, safety checks, and interactive interface
- `plugins/` — feature modules loaded automatically
- `tests/` — offline tests
- `docs/legacy/` — retained copies of the original language-mixed guides

See `README.md`, `COMMANDS-LIST.txt`, `BOTCONTROLLER_COMMANDS.txt`, and `SECURITY.md` for additional information.
