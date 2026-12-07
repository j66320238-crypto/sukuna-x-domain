# GitHub Publishing Checklist

## Before publishing publicly

- [ ] Confirm ownership or permission to redistribute every file. Several modules identify themselves as ports; review their provenance and compatible licenses.
- [ ] Choose and add a license only after rights are confirmed. No license is included in this archive.
- [ ] Review `plugins/`, `selftest.py`, and the legacy update feature. Some existing commands can send repeated messages, change profiles, or capture media; do not use them against people or accounts without authorization.
- [ ] Review the Git diff and ensure no `.session`, `.env`, API hash, bot token, account JSON, private logs, or `data/` content is staged.
- [ ] Run `python -m pytest -q` and check the GitHub Actions result on Windows and Linux.
- [ ] Confirm the Python versions in the README match the versions tested by CI.
- [ ] Create a private test repository first if you are unsure about ownership or repository visibility.

## Current automated checks

`.github/workflows/tests.yml` runs the offline test suite on Python 3.11 and 3.12 on Windows and Ubuntu. It does not run `selftest.py` and does not authenticate with Telegram.

A passing test suite does not prove that every live Telegram command, optional network integration, update source, or remote dependency is safe or error-free. Review changes before each release.
