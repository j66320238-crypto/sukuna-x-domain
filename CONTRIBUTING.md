# Contributing

Thanks for helping improve Sukuna-X Domain.

## Before opening a pull request

1. Review the existing plugin and core patterns. Keep unrelated features and user data untouched.
2. Never commit API credentials, session files, bot tokens, private logs, or data from real chats.
3. Add or update offline tests for behavior changes. Do not run `selftest.py` in CI; it logs into Telegram and can send messages or change account/chat state.
4. Run:

   ```bash
   python -m pytest -q
   ```

5. Keep documentation accurate and in English. Do not describe rate limits as a way to bypass enforcement or guarantee account safety.
6. Only contribute code you wrote or are authorized to redistribute. Include attribution and compatible licensing information for ported code.

## Pull request checklist

- [ ] The change has a clear purpose and does not remove unrelated commands.
- [ ] Offline tests pass locally.
- [ ] No secrets, personal data, generated caches, or virtual environments are included.
- [ ] User-facing documentation and safety notes are updated.
