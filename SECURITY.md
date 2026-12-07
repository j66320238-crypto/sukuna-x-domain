# Security Policy

## Sensitive data

This application can store Telegram sessions, API credentials, bot tokens, account metadata, cached media, and logs on the local machine. Treat the entire `data/` directory as sensitive. Keep it out of GitHub, cloud-sync folders, public backups, and screenshots. Revoke and replace any token that may have been exposed.

## Reporting a vulnerability

Do not report session files, API hashes, bot tokens, phone numbers, or private chat data in a public issue. If GitHub private vulnerability reporting is enabled for this repository, use **Security → Report a vulnerability**. Otherwise contact the repository maintainer privately and include a minimal reproduction with all secrets removed.

## Updates and third-party code

Review source changes before updating or installing third-party plugins. The application's legacy updater downloads and installs remote code; use it only when you trust the configured source and have a backup. This project currently does not verify signed update artifacts.

## Responsible use

Test with accounts, bots, and chats you own or are authorized to manage. Do not use the software for harassment, unsolicited messages, impersonation, unauthorized access, or evading platform restrictions. Follow Telegram's current terms and applicable law.
