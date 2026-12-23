# ── SUKUNA-X DOMAIN maintenance commands ─────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine


def _format_bytes(size):
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024


def _data_usage(limit=10000):
    total_bytes = 0
    file_count = 0
    truncated = False
    if not os.path.isdir(DATA_DIR):
        return file_count, total_bytes, truncated
    for current, dirs, files in os.walk(DATA_DIR, followlinks=False):
        dirs[:] = sorted(name for name in dirs
                         if not os.path.islink(os.path.join(current, name)))
        for name in sorted(files):
            path = os.path.join(current, name)
            if os.path.islink(path):
                continue
            if file_count >= limit:
                truncated = True
                return file_count, total_bytes, truncated
            try:
                total_bytes += os.path.getsize(path)
                file_count += 1
            except OSError:
                continue
    return file_count, total_bytes, truncated


def _plugin_audit(plugin_dir=None, loaded=None):
    if plugin_dir is None:
        plugin_dir = os.path.dirname(__file__)
    disk_plugins = {
        name[:-3] for name in os.listdir(plugin_dir)
        if name.endswith(".py") and not name.startswith("_")
    }
    loaded_plugins = set(command_registry if loaded is None else loaded)
    return sorted(disk_plugins), sorted(disk_plugins - loaded_plugins)


def register_maintenance(client):
    @client.on(events.NewMessage(outgoing=True, pattern=r"^[.!]doctor$"))
    async def doctor_handler(event):
        checks = [
            ("Python", "supported" if sys.version_info >= (3, 10) else "upgrade to 3.10+"),
            ("Telethon", telethon_version),
            ("Data directory", "writable" if os.path.isdir(DATA_DIR) and os.access(DATA_DIR, os.W_OK) else "missing or not writable"),
            ("Telegram credentials", "configured" if API_ID and API_HASH else "not configured"),
            ("Git", "available" if shutil.which("git") else "not installed (optional)"),
            ("Optional packages", ", ".join(name for name, active in (
                ("Pillow", _HAS_PIL), ("psutil", _HAS_PSUTIL)) if active) or "none detected"),
        ]
        lines = ["🧰 **SUKUNA-X setup doctor**", ""]
        lines.extend(f"• **{name}:** `{value}`" for name, value in checks)
        lines.extend(["", "No credential values or session data are shown."])
        await event.edit("\n".join(lines))

    @client.on(events.NewMessage(outgoing=True, pattern=r"^[.!]datausage$"))
    async def datausage_handler(event):
        count, size, truncated = _data_usage()
        note = "\n• Scan stopped at the 10,000-file limit." if truncated else ""
        await event.edit(
            "💾 **Local data usage**\n"
            f"• Files scanned: `{count}`\n"
            f"• Total size: `{_format_bytes(size)}`{note}\n"
            "• File names and contents are not displayed."
        )

    @client.on(events.NewMessage(outgoing=True, pattern=r"^[.!]plugcheck$"))
    async def plugcheck_handler(event):
        disk_plugins, missing = _plugin_audit()
        lines = [
            "🔌 **Plugin registration check**",
            f"• Plugin files: `{len(disk_plugins)}`",
            f"• Registered: `{len(disk_plugins) - len(missing)}`",
        ]
        if missing:
            lines.append("• Not registered: " + ", ".join(f"`{name}`" for name in missing))
            lines.append("Check startup logs for import or registration errors.")
        else:
            lines.append("• All plugin files are registered.")
        await event.edit("\n".join(lines))

    @client.on(events.NewMessage(outgoing=True, pattern=r"^[.!]healthcheck$"))
    async def healthcheck_handler(event):
        checks = [
            ("Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"),
            ("Telethon", telethon_version),
            ("Data directory", "ready" if os.path.isdir(DATA_DIR) else "missing"),
            ("API credentials", "configured" if API_ID and API_HASH else "not configured"),
            ("Pillow", "available" if _HAS_PIL else "optional / not installed"),
            ("psutil", "available" if _HAS_PSUTIL else "optional / not installed"),
        ]
        lines = ["🩺 **SUKUNA-X health check**", ""]
        lines.extend(f"• **{name}:** `{value}`" for name, value in checks)
        lines.extend(["", "🔒 Secrets and session values are never shown."])
        await event.edit("\n".join(lines))

    @client.on(events.NewMessage(outgoing=True, pattern=r"^[.!]version$"))
    async def version_handler(event):
        from core.inline_menu import brand_name, brand_icon, brand_version, menu_cfg_load
        cfg = menu_cfg_load()
        bn = brand_name(cfg) or "Private Userbot"
        bi = brand_icon(cfg, "⚡")
        bv = brand_version(cfg)
        ver_line = f"`{bv}`" if bv else "`Hidden` (`.menuver on`)"
        await event.edit(
            f"{bi + ' ' if bi else ''}**{bn}**\n"
            f"• Version: {ver_line}\n"
            f"• Python: `{platform.python_version()}`\n"
            f"• Telethon: `{telethon_version}`"
        )


COMMANDS_MAINTENANCE = {
    "description": "Safe local setup, storage, runtime, and version checks",
    "commands": [
        (".doctor", "Diagnose local setup without exposing credentials"),
        (".plugcheck", "Compare plugin files with the loaded plugin registry"),
        (".datausage", "Show local runtime-data size without listing file names"),
        (".healthcheck", "Check runtime and optional dependencies without exposing secrets"),
        (".version", "Show Sukuna-X, Python and Telethon versions"),
    ],
}
