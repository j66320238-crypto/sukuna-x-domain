# Maintenance and GitHub-readiness notes

This folder was created from the supplied v7.13 ZIP. Existing plugins and commands were retained. Original language-mixed guides are preserved under `docs/legacy/`; the root README, setup guide, command overview, and BotController overview are now English.

## Added and improved

- `.doctor`, `.plugcheck`, and `.datausage` add local setup, plugin-registration, and storage checks. `.healthcheck` and `.version` provide runtime diagnostics without showing credentials or session values.
- Windows startup now uses a Windows-native process lock instead of importing the unavailable `fcntl` module.
- The test-bot requires a positive `OWNER_ID`; the old `0 = anyone` fallback is disabled.
- TLS certificate failures now fail closed; HTTPS verification is no longer bypassed.
- `tgcrypto` is optional so installation does not require a native compiler on unsupported Python/OS combinations.
- Windows setup/start scripts, UTF-8 console logging, GitHub Actions CI, security guidance, contribution notes, and a publish checklist were added.
- Regression tests were made isolated from project data and updated to check current English error text.
- `.gitignore` no longer hides the required `core/config.py`; local root config, sessions, runtime data, caches, and archives remain ignored.
- Test-created runtime folders/caches and local state JSON files were removed from the upload folder. The original state files were preserved separately in a sibling local backup folder, not in the release ZIP.

## Validation

- `python -m pytest -q`: **38 passed** on Windows/Python 3.14 in the local test environment.
- Python module compilation and PowerShell setup-script parsing were checked.
- Full delivery ZIP integrity was verified. Runtime `data/`, sessions, caches, virtual environments, and secrets are excluded from the ZIP.

GitHub Actions additionally covers Python 3.11/3.12 on Windows and Ubuntu. It does not run `selftest.py`, which logs into Telegram and can send messages or change remote state.

## Publishing and retained legacy behavior

- No third-party repositories were merged. Git is not installed in this environment, and copying unreviewed remote code over the supplied project would be unsafe.
- No license was added because ownership and compatible licenses for all ported modules need review first. See `PUBLISHING-CHECKLIST.md` before making the repository public.
- The existing plugins and command names remain. Some legacy plugin replies/help still use mixed-language text; the newly added diagnostics and GitHub-facing documentation are English. A full translation of every legacy plugin response needs a separate reviewed pass.
- Existing automation capabilities remain for compatibility. Use only on accounts/chats you control and never for unsolicited messaging, harassment, impersonation, or policy evasion.
