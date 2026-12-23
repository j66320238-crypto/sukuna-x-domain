#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/ui.py — SUKUNA-X DOMAIN v7.0 PHANTOM EDITION UI engine
════════════════════════════════════════════════════════════════
• .help  — ultra-premium paginated help (module view + search)
• .menu  — INTERACTIVE BUTTON MENU (Ultroid/Friday style, auto text fallback)
• .cmds  — full command list, paginated
• .plist — plugin table with load-times
• .stats — deep bot statistics
• .alive — premium online card with random Sukuna quote
• .stop .tasks .restart .update .crashlog — core controls
"""
import asyncio
import os
import re
import sys
import time
import random
import platform

from telethon import events

from .banner import BOT_VERSION
from .helpers import _fmt_uptime
from .safety import SAFETY, safety_line
from . import state as _state
from .store import DATA_DIR
from .accounts import ACCOUNT

import logging
log = logging.getLogger("userbot")


# ────────────────────────────────────────────────────────────────────────
#  v7.9 SHARED UPDATE ENGINE — used by .update AND .updateuserbot
#  Route 0 (NEW): SELF-HOSTED update channel — version.json + full ZIP
#  served from our own alwaysdata web space. Every deploy uploads the
#  fresh build there first, so .update works even when GitHub is behind.
#  Route 1: git fetch → version-guard → reset --hard (dirty-tree safe).
#  Route 2: GitHub tarball fallback when .git is missing or git breaks.
#  NEVER touches data/ or *.session. Version guard: NEVER downgrades —
#  older remote is refused even with `force` (equal needs force).
# ────────────────────────────────────────────────────────────────────────
_REPO = "j66320238-crypto/sukuna-x-domain"
_UPDATE_CHANNEL = "https://tgidsellerindian.alwaysdata.net/sukuna-update"


def _ver_tuple(v):
    try:
        return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])
    except Exception:
        return (0,)


def _skip_rel(rel: str) -> bool:
    """True = never install this path (protects sessions + runtime data)."""
    rel = rel.replace("\\", "/")
    return (not rel or rel == "data" or rel.startswith("data/")
            or rel == ".git" or rel.startswith(".git/") or "/.git/" in rel
            or rel.endswith(".session") or rel.endswith(".session-journal")
            or "__pycache__" in rel)


def _channel_engine(base, force):
    """Route 0 — self-hosted update channel.
    Returns (ok, msg), or None to fall through to git/tarball routes."""
    import json as _json
    import zipfile as _zipfile
    import tempfile as _tempfile
    import urllib.request as _urlreq
    import urllib.parse as _urlparse
    try:
        req = _urlreq.Request(
            _UPDATE_CHANNEL + "/version.json?nocache=" + str(int(time.time())),
            headers={"User-Agent": "SukunaX-Updater/" + BOT_VERSION,
                     "Cache-Control": "no-cache"})
        with _urlreq.urlopen(req, timeout=30) as resp:
            meta = _json.loads(resp.read().decode("utf-8", "replace"))
        rv = str(meta.get("version", "")).strip()
        if not rv:
            return None
        if _ver_tuple(rv) < _ver_tuple(BOT_VERSION):
            return False, (f"already-latest|local v{BOT_VERSION} > "
                           f"channel v{rv}")
        if _ver_tuple(rv) == _ver_tuple(BOT_VERSION) and not force:
            return False, (f"already-latest|local v{BOT_VERSION} = "
                           f"channel v{rv}")
        fname = str(meta.get("file") or ("sukuna-v" + rv + ".zip")).strip()
        url = _UPDATE_CHANNEL + "/" + _urlparse.quote(fname)
        tmpd = _tempfile.mkdtemp(prefix="sukuna_up_")
        zpath = os.path.join(tmpd, "update.zip")
        try:
            req = _urlreq.Request(url, headers={
                "User-Agent": "SukunaX-Updater/" + BOT_VERSION})
            with _urlreq.urlopen(req, timeout=300) as resp, \
                    open(zpath, "wb") as fh:
                fh.write(resp.read())
            extracted = 0
            with _zipfile.ZipFile(zpath) as zf:
                names = [n for n in zf.namelist() if not n.endswith("/")]
                # strip a common top-level folder (GitHub-style zips)
                tops = {n.split("/", 1)[0] for n in names}
                prefix = ""
                if len(tops) == 1:
                    t = next(iter(tops))
                    if t not in ("bot.py", "userbot.py", "core", "plugins",
                                 "data", "requirements.txt"):
                        prefix = t + "/"
                for n in names:
                    rel = n[len(prefix):] if prefix and n.startswith(prefix) \
                        else n
                    if _skip_rel(rel):
                        continue
                    dest = os.path.join(base, rel)
                    parent = os.path.dirname(dest)
                    if parent:
                        os.makedirs(parent, exist_ok=True)
                    with zf.open(n) as srcf, open(dest, "wb") as out:
                        out.write(srcf.read())
                    extracted += 1
            return True, (f"v{rv} via update channel — {extracted} files")
        finally:
            try:
                import shutil as _sh
                _sh.rmtree(tmpd, ignore_errors=True)
            except Exception:
                pass
    except Exception:
        return None              # channel down / missing → git/tarball routes


def _update_engine(base, force):
    """Synchronous (run in executor). Returns (ok: bool, message: str)."""
    import subprocess
    # ── route 0: SELF-HOSTED update channel (fastest, always fresh) ──
    # v7.9.1 FIX: ye engine pehle se maujood tha par _update_engine me WIRE
    # nahi tha — isliye .update hamesha git/tarball route par jaata tha aur
    # "already latest (remote)" bolta tha. Ab channel pehle check hota hai.
    try:
        _r0 = _channel_engine(base, force)
    except Exception:
        _r0 = None
    if _r0 is not None:
        return _r0          # (ok, msg) — None = channel down → aage badho
    # ── route 1: git (reset --hard — dirty-tree safe) ──
    if os.path.isdir(os.path.join(base, ".git")):
        try:
            subprocess.run(["git", "fetch", "origin"], cwd=base,
                           capture_output=True, text=True, timeout=120)
            b = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                               cwd=base, capture_output=True, text=True,
                               timeout=30)
            branch = (b.stdout or "main").strip() or "main"
            r = subprocess.run(
                ["git", "show", f"origin/{branch}:core/config.py"],
                cwd=base, capture_output=True, text=True, timeout=30)
            m = re.search(r"BOT_VERSION\s*=\s*[\"']([\d.]+)[\"']",
                          r.stdout or "")
            rv = m.group(1) if m else None
            # 🛡 version guard — refuse to downgrade a newer deployment
            if rv:
                rv_t = _ver_tuple(rv)
                if rv_t < _ver_tuple(BOT_VERSION):
                    return False, (f"already-latest|local v{BOT_VERSION} > "
                                   f"remote v{rv}")
                if rv_t == _ver_tuple(BOT_VERSION) and not force:
                    return False, (f"already-latest|local v{BOT_VERSION} = "
                                   f"remote v{rv}")
            r = subprocess.run(["git", "reset", "--hard", f"origin/{branch}"],
                               cwd=base, capture_output=True, text=True,
                               timeout=120)
            if r.returncode == 0:
                return True, ("git reset --hard origin/" + branch)[-300:]
            return False, ((r.stdout or "") + (r.stderr or ""))[-300:]
        except Exception:
            pass            # git broken → tarball route below
    # ── route 2: GitHub tarball (no .git / git failed) ──
    import tarfile as _tarfile
    import tempfile as _tempfile
    import urllib.request as _urlreq
    url = f"https://codeload.github.com/{_REPO}/tar.gz/refs/heads/main"
    tmpd = _tempfile.mkdtemp(prefix="sukuna_up_")
    tgz = os.path.join(tmpd, "repo.tar.gz")
    try:
        req = _urlreq.Request(url, headers={
            "User-Agent": "SukunaX-Updater/" + BOT_VERSION})
        with _urlreq.urlopen(req, timeout=90) as resp, open(tgz, "wb") as fh:
            fh.write(resp.read())
        # 🛡 version guard — read remote BOT_VERSION from the tarball
        with _tarfile.open(tgz, "r:gz") as tf:
            for m in tf.getmembers():
                if m.name.endswith("core/config.py"):
                    try:
                        head = tf.extractfile(m).read(4096).decode(
                            "utf-8", "ignore")
                    except Exception:
                        head = ""
                    mm = re.search(
                        r"BOT_VERSION\s*=\s*[\"']([\d.]+)[\"']", head)
                    if mm:
                        rv_t = _ver_tuple(mm.group(1))
                        if rv_t < _ver_tuple(BOT_VERSION):
                            return False, (
                                f"already-latest|local v{BOT_VERSION} > "
                                f"remote v{mm.group(1)}")
                        if rv_t == _ver_tuple(BOT_VERSION) and not force:
                            return False, (
                                f"already-latest|local v{BOT_VERSION} = "
                                f"remote v{mm.group(1)}")
                    break
        extracted = 0
        with _tarfile.open(tgz, "r:gz") as tf:
            for m in tf.getmembers():
                parts = m.name.split("/", 1)
                if len(parts) != 2:
                    continue          # top-level dir itself — skip
                rel = parts[1]
                if (rel.startswith("data/") or rel.startswith(".git/")
                        or "/.git/" in rel or rel.endswith(".session")
                        or rel.endswith(".session-journal")):
                    continue          # never touch sessions/data
                dest = os.path.join(base, rel)
                if m.isdir():
                    try:
                        os.makedirs(dest, exist_ok=True)
                    except Exception:
                        pass
                    continue
                if not m.isfile():
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with tf.extractfile(m) as srcf, open(dest, "wb") as out:
                    out.write(srcf.read())
                extracted += 1
        return True, f"{extracted} files updated from GitHub"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"[:200]
    finally:
        try:
            import shutil as _sh
            _sh.rmtree(tmpd, ignore_errors=True)
        except Exception:
            pass

# ────────────────────────────────────────────────────────────────────────
#  MODULE ICONS + ORDER
# ────────────────────────────────────────────────────────────────────────
_MODULE_ICONS = {
    "admin": "🛠", "afk": "😴", "ai": "🧠", "animations": "🎬", "antipm": "🛡",
    "chat": "💬", "dp": "🖼", "events": "👋", "extra": "🌟", "farmer": "🎮", "fun": "🎲",
    "games": "🎮", "idvault": "🔐", "info": "🔎", "media": "🖼️", "misc": "⚙️",
    "net": "🌐", "party": "🎉", "prememoji": "✨", "profile": "👤", "raid": "⚔️", "remind": "⏰",
    "safety": "🛡️", "spam": "📨", "stickers": "🩹", "sukuna": "👑", "tags": "🏷",
    "texttools": "🔤", "tools": "🧰", "util": "🧷", "web": "🌍", "power": "⚡",
    "botcontroller": "🤖", "settings": "⚙️",
}

_MENU_ORDER = [
    "sukuna", "ai", "animations", "profile", "dp", "idvault", "prememoji", "admin",
    "extra", "farmer", "fun", "games", "tools", "power", "media", "stickers", "spam", "raid",
    "botcontroller", "settings",
    "chat", "events", "info", "net", "web", "misc", "party", "tags",
    "texttools", "util", "afk", "antipm", "remind", "safety",
]

_SUKUNA_QUOTES = [
    "“I am the one who stands above all curses.” 👑",
    "“Know your place, fool.” ⛩️",
    "“The King of Curses does not wait.” 🔥",
    "“Malevolent Shrine — open.” 🏯",
    "“Strength is the only truth.” ⚔️",
    "“You were born to serve my domain.” 🖤",
    "“Cleave. Dismantle. Done.” 🗡️",
    "“Bored… entertain me.” 🎭",
]

_CB_PREFIX = "s7x:"
_MENU_PER_PAGE = 15   # button menu modules per page (5 rows x 3)
_HELP_PER_PAGE = 12   # text help modules per page (2 columns x 6 rows)
_CMDS_PER_PAGE = 60

# ── PLUGIN TYPES / CATEGORIES (v7.0+) ────────────────────────────────────
_MODULE_TYPES = {
    # 👑 special
    "sukuna": "Special", "farmer": "Special", "raid": "Special",
    # 🧠 ai & media
    "ai": "AI & Media", "music": "AI & Media", "web": "AI & Media",
    "media": "AI & Media", "stickers": "AI & Media", "animations": "AI & Media",
    "dp": "AI & Media",
    # 👤 profile & identity
    "profile": "Profile", "antipm": "Profile", "afk": "Profile", "idvault": "Profile",
    # 🛠 group admin
    "admin": "Group Admin", "tags": "Group Admin", "events": "Group Admin",
    "chat": "Group Admin",
    # 🔧 utility
    "tools": "Utility", "misc": "Utility", "util": "Utility", "net": "Utility",
    "info": "Utility", "texttools": "Utility", "remind": "Utility",
    "safety": "Utility", "apis": "Utility", "power": "Utility",
    # 🎉 fun
    "fun": "Fun", "party": "Fun", "extra": "Fun", "games": "Fun", "prememoji": "Fun",
    # 📨 mass actions
    "spam": "Mass Actions",
    # 🤖 bot army
    "botcontroller": "Mass Actions",
    # ⚙️ settings (customization hub)
    "settings": "Settings",
}

_TYPE_ICONS = {
    "Special": "👑", "AI & Media": "🧠", "Profile": "👤",
    "Group Admin": "🛠", "Utility": "🔧", "Fun": "🎉", "Mass Actions": "📨",
    "Settings": "⚙️",
}


def _module_type(name: str) -> str:
    meta = _state.command_registry.get(name) or {}
    return meta.get("type") or _MODULE_TYPES.get(name, "Utility")



def _module_icon(name: str) -> str:
    return _MODULE_ICONS.get(name, "📦")


def _total_commands() -> int:
    return sum(len(m.get("commands", [])) for m in _state.command_registry.values())


def _ordered_modules():
    reg = _state.command_registry
    return sorted(reg.items(),
                  key=lambda x: (_MENU_ORDER.index(x[0]) if x[0] in _MENU_ORDER else 999, x[0]))


def _sep(char="─", n=28) -> str:
    return char * n


# ────────────────────────────────────────────────────────────────────────
#  TEXT RENDERERS (shared by .help text menu and button fallbacks)
# ────────────────────────────────────────────────────────────────────────
def _brand_header_line() -> str:
    from .inline_menu import brand_name, brand_icon, brand_version, menu_cfg_load
    c = menu_cfg_load()
    bn = brand_name(c)
    bi = brand_icon(c, "⚡")
    bv = brand_version(c)
    lines = []
    if bn:
        lines.append(f"✦━━━━━━〔 {bi + ' ' if bi else ''}**{bn}**{' ' + bi if bi else ''} 〕━━━━━━✦")
    if bv:
        lines.append(f"        👑 **{bv}** 👑")
    return "\n".join(lines)


def _brand_footer_tag() -> str:
    from .inline_menu import brand_name, brand_version, menu_cfg_load
    c = menu_cfg_load()
    parts = []
    bn = brand_name(c)
    bv = brand_version(c)
    if bn:
        parts.append(bn)
    if bv:
        parts.append(bv)
    return " ".join(parts)


def _render_home_text(page: int) -> str:
    mods = _ordered_modules()
    total = len(mods)
    pages = max(1, (total + _HELP_PER_PAGE - 1) // _HELP_PER_PAGE)
    page = max(1, min(page, pages))
    chunk = mods[(page - 1) * _HELP_PER_PAGE: page * _HELP_PER_PAGE]

    col_lines = []
    for i in range(0, len(chunk), 2):
        name, meta = chunk[i]
        l_text = f"{_module_icon(name)} `{name}`({len(meta.get('commands', []))})"
        if i + 1 < len(chunk):
            rname, rmeta = chunk[i + 1]
            r_text = f"{_module_icon(rname)} `{rname}`({len(rmeta.get('commands', []))})"
            col_lines.append(f"{l_text:<24} {r_text}")
        else:
            col_lines.append(l_text)

    uptime = _fmt_uptime(time.time() - _state.START_TIME)
    nav = []
    if page > 1:
        nav.append(f"◀ `.help {page - 1}`")
    nav.append(f"📄 {page}/{pages}")
    if page < pages:
        nav.append(f"`.help {page + 1}` ▶")

    bh = _brand_header_line()
    return (
        (f"{bh}\n" if bh else "") +
        f"🧩 `{total}` plugins • ⌨️ `{_total_commands()}` cmds • ⏱ `{uptime}`\n"
        f"{_sep()}\n"
        f"📚 **HELP MENU** — Page {page}/{pages}\n"
        f"{_sep()}\n"
        + "\n".join(col_lines) + "\n"
        f"{_sep()}\n"
        f"🧭 {'  ·  '.join(nav)}\n"
        f"🔍 `.help <module>` details · `.help <word>` search\n"
        f"🕹 `.menu` interactive buttons · `.cmds` all commands\n"
        f"📜 `.plist` plugins · `.stats` statistics\n"
        f"⚡ Quick: `.alive` `.anims` `.mhelp` `.help sukuna`\n"
        f"🛡️ {safety_line()}"
    )[:3950]


def _render_module_text(mod: str) -> str:
    meta = _state.command_registry.get(mod)
    if not meta:
        return f"⚠️ Module `{mod}` not found. Try `.help`."
    icon = _module_icon(mod)
    cmds = meta.get("commands", [])
    desc = meta.get("description", mod)
    lines = [
        f"✦━━━━━━〔 {icon} **{desc.upper()}** 〕━━━━━━✦",
        f"🧩 `{len(cmds)}` commands • module: `{mod}`",
        _sep(),
    ]
    for cmd, help_text in cmds:
        lines.append(f"• `{cmd}` — {help_text}")
    btag = _brand_footer_tag()
    lines += [
        _sep(),
        f"🔙 `.help` back to menu · 🔍 `.help <word>` search",
        f"⚡ {btag + ' • ' if btag else ''}`{_total_commands()}` total cmds",
    ]
    return "\n".join(lines)[:3950]


def _render_search_text(query: str) -> str:
    low = query.lower()
    hits = []
    for mod, meta in _state.command_registry.items():
        for cmd, help_text in meta.get("commands", []):
            if low in cmd.lower() or low in help_text.lower() or low in mod.lower():
                hits.append((mod, cmd, help_text))
    if not hits:
        mods = ", ".join(f"`{m}`" for m, _ in _ordered_modules())
        return f"⚠️ No match for `{query}`.\n\n📦 Modules: {mods}"
    lines = [f"🔍 **{len(hits)} results for `{query}`**", _sep()]
    for mod, cmd, help_text in hits[:25]:
        lines.append(f"• {_module_icon(mod)} `{cmd}` — {help_text} ({mod})")
    if len(hits) > 25:
        lines.append(f"…and {len(hits) - 25} more. Be specific.")
    return "\n".join(lines)[:3950]


# ────────────────────────────────────────────────────────────────────────
#  BUTTON MENU BUILDERS (interactive, Ultroid-style)
# ────────────────────────────────────────────────────────────────────────
def _home_button_text() -> str:
    uptime = _fmt_uptime(time.time() - _state.START_TIME)
    bh = _brand_header_line()
    return (
        (f"{bh}\n" if bh else "") +
        f"🧩 `{len(_state.command_registry)}` plugins • ⌨️ `{_total_commands()}` commands\n"
        f"⏱ Uptime `{uptime}`\n"
        f"{_sep()}\n"
        f"🕹 **Tap a module below** to see its commands.\n"
        f"📜 `.plist` plugin stats · `.stats` deep stats\n"
        f"🛡️ {safety_line()}"
    )[:3900]


def _menu_buttons(page: int):
    mods = _ordered_modules()
    pages = max(1, (len(mods) + _MENU_PER_PAGE - 1) // _MENU_PER_PAGE)
    page = max(1, min(page, pages))
    chunk = mods[(page - 1) * _MENU_PER_PAGE: page * _MENU_PER_PAGE]

    rows, row = [], []
    for name, meta in chunk:
        label = f"{_module_icon(name)} {name} ({len(meta.get('commands', []))})"
        row.append((label, f"{_CB_PREFIX}mod:{name}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    nav = []
    nav.append(("⏮", f"{_CB_PREFIX}page:1") if page > 1 else ("·", f"{_CB_PREFIX}noop"))
    nav.append(("◀ Prev", f"{_CB_PREFIX}page:{page - 1}") if page > 1 else ("·", f"{_CB_PREFIX}noop"))
    nav.append((f"🗂 {page}/{pages}", f"{_CB_PREFIX}noop"))
    nav.append(("Next ▶", f"{_CB_PREFIX}page:{page + 1}") if page < pages else ("·", f"{_CB_PREFIX}noop"))
    nav.append(("⏭", f"{_CB_PREFIX}page:{pages}") if page < pages else ("·", f"{_CB_PREFIX}noop"))
    rows.append(nav)
    return rows, pages


def _module_buttons(mod: str):
    return [[("🔙 Back to Menu", f"{_CB_PREFIX}page:1")],
            [("🏠 Home", f"{_CB_PREFIX}home")]]


# ────────────────────────────────────────────────────────────────────────
#  REGISTRATION
# ────────────────────────────────────────────────────────────────────────
def register_builtin_commands(client) -> None:

    # ── .stop ────────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stop(?:\s+(\S+))?$"))
    async def _stop_handler(event):
        if not _state.stop_processes:
            return await event.edit("⏹ **No active tasks.** 🛡️ All quiet.")
        target = event.pattern_match.group(1)
        if target:
            task = _state.stop_processes.get(target)
            if task is None:
                return await event.edit(f"⚠️ No task `{target}`. See `.tasks`.")
            if task.done():
                _state.stop_processes.pop(target, None)
                return await event.edit(f"ℹ️ `{target}` already finished.")
            task.cancel()
            _state.stop_processes.pop(target, None)
            return await event.edit(f"⏹ `{target}` stopped. 🛡️", link_preview=False)
        stopped = sum(1 for t in _state.stop_processes.values() if not t.done())
        for t in list(_state.stop_processes.values()):
            if not t.done():
                t.cancel()
        _state.stop_processes.clear()
        await event.edit(f"⏹ `{stopped}` task(s) stopped. 🛡️ Idle.", link_preview=False)

    # ── .tasks ───────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.tasks$"))
    async def _tasks_handler(event):
        if not _state.stop_processes:
            return await event.edit("📭 No active tasks. Everything idle.")
        lines = ["✦ ━━━〔 🧵 ACTIVE TASKS 〕━━━ ✦"]
        for name, task in _state.stop_processes.items():
            st = "✅ done" if task.done() else "🔄 running"
            lines.append(f"┃ • `{name}` — {st}")
        lines.append("✦ ━━━━━━━━━━━━━━━━━━━ ✦")
        lines.append("`.stop` kill all · `.stop <name>` kill one")
        await event.edit("\n".join(lines), link_preview=False)

    # ── .alive ───────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.alive$"))
    async def _alive_handler(event):
        t0 = time.time()
        me = await client.get_me()
        ping = (time.time() - t0) * 1000
        uname = f"@{me.username}" if me.username else "no username"
        try:
            dc = client.session.dc_id or "—"
        except Exception:
            dc = "—"
        acct = ACCOUNT.get("name") if isinstance(ACCOUNT, dict) else "main"
        quote = random.choice(_SUKUNA_QUOTES)
        await event.edit("⚡ Checking pulse…", link_preview=False)
        await asyncio.sleep(0.3)
        from .inline_menu import brand_name, brand_icon, brand_version, menu_cfg_load
        _bc = menu_cfg_load()
        _bn, _bi, _bv = brand_name(_bc), brand_icon(_bc, "⚡"), brand_version(_bc)
        _hdr = (f"✦━━━━━━〔 {_bi + ' ' if _bi else ''}**{_bn}**{' ' + _bi if _bi else ''} 〕━━━━━━✦\n" if _bn else "")
        _status_line = "💚 **ONLINE & DANGEROUS**" + (f" • `{_bv}`" if _bv else "")
        await event.edit(
            f"{_hdr}"
            f"{_status_line}\n"
            f"{_sep()}\n"
            + (f"┃ 👤 **Owner** : {me.first_name} ({uname}) `[{me.id}]`\n" if _bc.get("show_owner", True) else "")
            + f"┃ 🏷 **Account** : `{acct}` • 📡 DC `{dc}`\n"
            f"┃ 🏓 **Ping** : `{ping:.0f} ms`" + (f" • ⏱ **Up** : `{_fmt_uptime(time.time() - _state.START_TIME)}`" if _bc.get("show_uptime", True) else "") + "\n"
            + (f"┃ 🧩 **Plugins** : `{len(_state.command_registry)}` • ⌨️ **Cmds** : `{_total_commands()}`\n" if (_bc.get("show_mods", True) or _bc.get("show_cmds", True)) else "")
            + (f"┃ 🛡️ {safety_line()}\n" if _bc.get("show_shield", True) else "")
            + f"{_sep()}\n"
            + (f"🖤 {_bc.get('custom_sub') or quote}\n" if _bc.get("show_tagline", True) else "")
            + f"📖 `.help` · 🕹 `.menu` · 🎬 `.anims` · 📜 `.plist` · 📊 `.stats`",
            link_preview=False,
        )

    # ── .help / .h ──────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:help|h)(?:\s+([\s\S]+))?$"))
    async def _help_handler(event):
        query = (event.pattern_match.group(1) or "").strip()
        low = query.lower().lstrip(".")
        if low in ("-i", "inline", "menu"):
            from .inline_menu import open_inline_menu
            return await open_inline_menu(client, event, query="menu")
        page = 1
        if low.isdigit():
            page = max(1, int(low))
            low = ""

        if low:
            # 1) exact/substring module match
            for mod, meta in _state.command_registry.items():
                desc = meta.get("description", mod)
                if low == mod.lower() or low == desc.lower() or low in mod.lower():
                    return await event.edit(_render_module_text(mod), link_preview=False)
            # 2) command search
            return await event.edit(_render_search_text(query), link_preview=False)

        await event.edit(_render_home_text(page), link_preview=False)

    # ── .ahelp : animated help loader (popular-repo style) ──────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.ahelp$"))
    async def _ahelp_handler(event):
        frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧"]
        labels = ["Booting menu…", "Loading plugins…", "Counting commands…",
                  "Summoning Sukuna…"]
        try:
            for i in range(4):
                await event.edit(
                    f"{frames[i % len(frames)]} **{labels[i]}**\n"
                    f"`{'█' * (i + 1) * 6}{'░' * (24 - (i + 1) * 6)}` "
                    f"{(i + 1) * 25}%",
                    link_preview=False)
                await asyncio.sleep(random.uniform(0.45, 0.75))
        except Exception:
            pass
        await event.edit(_render_home_text(1), link_preview=False)

    # ── .menu / .imenu : ultra-premium inline assistant-bot menu ────────
    from .inline_menu import open_inline_menu, register_menu_commands

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:menu|imenu)$"))
    async def _menu_handler(event):
        await open_inline_menu(client, event, query="menu")

    register_menu_commands(client)

    # ── callback router for button menu ─────────────────────────────────
    @client.on(events.CallbackQuery())
    async def _menu_callback(event):
        try:
            data = event.data.decode("utf-8", "ignore")
        except Exception:
            return
        if not data.startswith(_CB_PREFIX):
            return
        if _state.OWNER_ID and event.sender_id != _state.OWNER_ID:
            try:
                await event.answer("⛔ Only my owner can use this menu.", alert=True)
            except Exception:
                pass
            return
        try:
            await event.answer("⚡ Sukuna-X…")
        except Exception:
            pass
        action = data[len(_CB_PREFIX):]
        try:
            if action.startswith("page:"):
                page = int(action.split(":", 1)[1])
                buttons, _ = _menu_buttons(page)
                await event.edit(_home_button_text(), buttons=buttons, link_preview=False)
            elif action.startswith("mod:"):
                mod = action.split(":", 1)[1]
                await event.edit(_render_module_text(mod), buttons=_module_buttons(mod),
                                 link_preview=False)
            elif action == "home":
                buttons, _ = _menu_buttons(1)
                await event.edit(_home_button_text(), buttons=buttons, link_preview=False)
            # noop → do nothing
        except Exception as e:
            log.debug("Menu callback failed: %s", e)

    # ── .cmds : full command list, paginated ────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.cmds(?:\s+(\d+))?$"))
    async def _cmds_handler(event):
        page = int(event.pattern_match.group(1) or 1)
        all_cmds = []
        for mod, meta in _ordered_modules():
            for cmd, help_text in meta.get("commands", []):
                all_cmds.append(f"{_module_icon(mod)} `{cmd}` — {help_text} ({mod})")
        pages = max(1, (len(all_cmds) + _CMDS_PER_PAGE - 1) // _CMDS_PER_PAGE)
        page = max(1, min(page, pages))
        chunk = all_cmds[(page - 1) * _CMDS_PER_PAGE: page * _CMDS_PER_PAGE]
        nav = []
        if page > 1:
            nav.append(f"◀ `.cmds {page - 1}`")
        if page < pages:
            nav.append(f"`.cmds {page + 1}` ▶")
        await event.edit(
            f"✦ ━━━〔 ⌨️ ALL COMMANDS 〕━━━ ✦\n"
            f"📄 Page {page}/{pages} • {len(all_cmds)} commands total\n{_sep()}\n"
            + "\n".join(chunk) + "\n" + _sep() + "\n"
            + (" · ".join(nav) if nav else "last page")
            + "\n💡 `.help <module>` for module view",
            link_preview=False,
        )

    # ── .plist : plugin table grouped by TYPE ────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.plist$"))
    async def _plist_handler(event):
        by_type = {}
        for mod, meta in _ordered_modules():
            by_type.setdefault(_module_type(mod), []).append((mod, meta))
        type_order = ["Special", "AI & Media", "Profile", "Group Admin",
                      "Utility", "Fun", "Mass Actions", "Settings"]
        lines = [
            "✦ ━━━〔 🧩 PLUGIN LOADER 〕━━━ ✦",
            f"✅ `{len(_state.command_registry)}` plugins online • ⌨️ `{_total_commands()}` cmds",
            "─" * 28,
        ]
        for t in type_order:
            mods = by_type.get(t)
            if not mods:
                continue
            icon = _TYPE_ICONS.get(t, "📦")
            names = ", ".join(f"`{m}`" for m, _ in mods)
            lines.append(f"{icon} **{t}** ({len(mods)}): {names}")
        from .inline_menu import brand_version
        _bv = brand_version()
        lines += [
            "─" * 28,
            "⏱ Load times: `.pstats`",
            "📖 `.help <plugin>` details" + (f" • ⚡ {_bv}" if _bv else ""),
        ]
        await event.edit("\n".join(lines)[:3950], link_preview=False)

    # ── .pstats : per-plugin load times ─────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.pstats$"))
    async def _pstats_handler(event):
        from .inline_menu import brand_version
        _bv = brand_version()
        lines = [
            "✦ ━━━〔 ⏱ PLUGIN LOAD TIMES 〕━━━ ✦",
        ]
        for mod, meta in _ordered_modules():
            ms = _state.PLUGIN_LOAD_TIMES.get(mod)
            ms_txt = f"{ms:.0f}ms" if ms is not None else "—"
            lines.append(f"┃ {_module_icon(mod)} `{mod:<13}` "
                         f"{len(meta.get('commands', [])):>2} cmds · {ms_txt}")
        total = sum(_state.PLUGIN_LOAD_TIMES.values()) if _state.PLUGIN_LOAD_TIMES else 0
        lines += ["─" * 28, f"Σ total boot-load: `{total:.0f}ms`" + (f" • ⚡ {_bv}" if _bv else "")]
        await event.edit("\n".join(lines)[:3950], link_preview=False)

    # ── .stats : deep statistics ─────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stats$"))
    async def _stats_handler(event):
        from .inline_menu import brand_name, brand_version, menu_cfg_load
        _bc = menu_cfg_load()
        _bn, _bv = brand_name(_bc), brand_version(_bc)
        try:
            import core
            has_psutil = getattr(core, "_HAS_PSUTIL", False)
        except Exception:
            has_psutil = False
        _st_title = f"{_bn} STATS" if _bn else "STATS"
        lines = [f"✦ ━━━〔 📊 {_st_title} 〕━━━ ✦"]
        if _bv:
            lines.append(f"┃ ⚡ Version  : `{_bv}`")
        lines += [
            f"┃ ⏱ Uptime   : `{_fmt_uptime(time.time() - _state.START_TIME)}`",
            f"┃ 🧩 Plugins : `{len(_state.command_registry)}`  ·  ⌨️ Cmds `{_total_commands()}`",
            f"┃ 🧵 Tasks   : `{len(_state.stop_processes)}` active",
            _sep(),
            f"┃ 📨 Sends    : `{SAFETY.get('sends', 0)}`",
            f"┃ ✏️ Edits    : `{SAFETY.get('edits', 0)}`",
            f"┃ 🛡 Floods   : `{SAFETY.get('floods', 0)}`  ·  Breathers `{SAFETY.get('breathers', 0)}`",
            f"┃ ⏳ Waited   : `{SAFETY.get('blocked_waits', 0):.0f}s` saved from bans",
        ]
        try:
            dc = client.session.dc_id or "—"
            lines.append(f"┃ 📡 DC       : `{dc}`")
        except Exception:
            pass
        if has_psutil:
            import psutil
            vm = psutil.virtual_memory()
            try:
                cpu = psutil.cpu_percent(interval=0.2)
            except Exception:
                cpu = 0.0
            def _fb(n):
                for u in ("B", "KB", "MB", "GB"):
                    if n < 1024:
                        return f"{n:.1f}{u}"
                    n /= 1024
                return f"{n:.1f}TB"
            lines += [
                _sep(),
                f"┃ 🖥 CPU      : `{cpu:.1f}%`",
                f"┃ 💾 RAM      : `{_fb(vm.used)} / {_fb(vm.total)}` ({vm.percent}%)",
                f"┃ 🐍 Python   : `{platform.python_version()}`",
            ]
        else:
            lines.append("┃ 💡 `pip install psutil` for CPU/RAM stats")
        lines += [_sep("─"), f"🛡️ {safety_line()}"]
        await event.edit("\n".join(lines)[:3950], link_preview=False)

    # ── .restart ─────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.restart$"))
    async def _restart_handler(event):
        from .inline_menu import brand_name
        _bn = brand_name()
        await event.edit(f"♻️ Restarting {_bn}…" if _bn else "♻️ Restarting…", link_preview=False)
        await asyncio.sleep(0.8)
        for t in list(_state.stop_processes.values()):
            if not t.done():
                t.cancel()
        _state.stop_processes.clear()
        try:
            await client.disconnect()
        except Exception:
            pass
        os.execl(sys.executable, sys.executable, *sys.argv)

    # ── .update / .updateuserbot — shared v7.9 update flow ───────────────
    # Channel-first engine + auto-restart. `.update` = fast (no pip),
    # `.updateuserbot` = full (pip refresh + restart). `force` = re-install
    # the same version; NEVER downgrades past a newer local build.
    async def _run_update_flow(cl, event, force, with_pip):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        await event.edit("🔄 **SUKUNA-X updater** — checking for updates…",
                         link_preview=False)
        loop = asyncio.get_running_loop()
        code, out = await loop.run_in_executor(None, _update_engine,
                                               base, force)
        out = str(out).strip()
        if out.startswith("already-latest|"):
            detail = out.split("|", 1)[1]
            return await event.edit(
                "✅ **Already on the latest build.** 👑\n"
                f"┃ `{detail}`\n"
                "┃ new deploys land on the update channel automatically\n"
                "┃ `.update force` = re-install the current build",
                link_preview=False)
        if not code:
            return await event.edit(
                f"❌ **Update failed:**\n`{out}`\n\n"
                "💡 Check internet on the server, or deploy via SSH.",
                link_preview=False)
        msg = f"⬇️ **Updated!** `{out}`\n"
        if with_pip:
            def _pip():
                import subprocess
                req = os.path.join(base, "requirements.txt")
                if not os.path.exists(req):
                    return ""
                try:
                    r = subprocess.run([sys.executable, "-m", "pip",
                                        "install", "-q", "-r", req],
                                       cwd=base, capture_output=True,
                                       text=True, timeout=240)
                    return (r.stderr or r.stdout or "")[-200:]
                except Exception as e:
                    return str(e)[:150]

            pip_out = await loop.run_in_executor(None, _pip)
            if pip_out:
                msg += f"📦 pip: `{pip_out}`\n"
        msg += "♻️ Restarting now…"
        try:
            await event.edit(msg, link_preview=False)
        except Exception:
            pass
        await asyncio.sleep(1.2)
        for t in list(_state.stop_processes.values()):
            if not t.done():
                t.cancel()
        _state.stop_processes.clear()
        try:
            await cl.disconnect()
        except Exception:
            pass
        os.execl(sys.executable, sys.executable, *sys.argv)

    # ── .update — update + auto-restart ─────────────────────────────────
    @client.on(events.NewMessage(outgoing=True,
                                 pattern=r"^\.update(?:\s+(force))?$"))
    async def _update_handler(event):
        await _run_update_flow(client, event,
                               bool(event.pattern_match.group(1)), False)

    # ── .updateuserbot — update + pip refresh + auto-restart ────────────
    @client.on(events.NewMessage(outgoing=True,
                                 pattern=r"^\.updateuserbot(?:\s+(force))?$"))
    async def _updateuserbot_handler(event):
        await _run_update_flow(client, event,
                               bool(event.pattern_match.group(1)), True)

    # ── .crashlog ────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.crashlog(?:\s+(\d+))?$"))
    async def _crashlog_handler(event):
        n = int(event.pattern_match.group(1) or 20)
        n = max(5, min(n, 100))
        path = os.path.join(DATA_DIR, "userbot.log")
        if not os.path.exists(path):
            return await event.edit("📜 No log yet — all clean. ✨")
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except Exception as e:
            return await event.edit(f"❌ {e}")
        tail = "".join(lines[-n:]).strip()
        if not tail:
            return await event.edit("📜 Log empty — all clean. ✨")
        shown = []
        for ln in tail.splitlines()[-n:]:
            if "ERROR" in ln or "CRITICAL" in ln:
                shown.append("🔴 " + ln[-180:])
            elif "WARNING" in ln:
                shown.append("🟠 " + ln[-180:])
            else:
                shown.append(ln[-180:])
        await event.edit(f"📜 Last {n} lines:\n```\n" + "\n".join(shown)[-3500:] + "\n```",
                         link_preview=False)

    log.info("Core UI v7.0 registered: premium help + interactive menu + stats")
