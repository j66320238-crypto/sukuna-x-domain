#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core/inline_menu.py — SUKUNA-X DOMAIN Ultra-Premium Inline Button Menu Engine v2.0
══════════════════════════════════════════════════════════════════════════════════
Features:
  • Wallpaper-First Luxury UI — 4 default HD wallpapers bundled locally in
    assets/menu_wallpapers/ (auto-rotates on every .menu!) with zero external lag
  • Full Custom Wallpaper Engine — `.menuwall add <url|pin.it>` or reply to ANY
    photo, delete, lock/fixed, shuffle/random, next/prev, rotate 90/180/270, preview,
    reset — plus live 🖼 WALLPAPERS studio buttons RIGHT INSIDE .menu!
  • ALL-COLORED Telegram Buttons (Bot API 9.4 / Telethon 1.42+) with 4 live palettes:
      vivid (default — every button colored!) · crimson · neon · classic
  • 3 Caption Densities (live switchable): clean (default) · title · full
  • 3 Visual Themes (live switchable): royal · cyber · compact
  • 3-Level Navigation (46 plugins mapped), Instant Inline Search (`@bot s <word>`),
    Live System Dashboard, Active Tasks, Close / Re-Open card
  • Owner + Sudo lock on InlineQuery AND CallbackQuery
  • Auto @BotFather /setinline + /setinlinefeedback + `.menubot auto`
  • Fast per-bot Telegram InputPhoto cache (uploads each wallpaper once!)
"""
from __future__ import annotations

import asyncio
import copy
import html
import inspect
import io
import logging
import os
import platform
import random
import re
import string
import time
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from telethon import Button, TelegramClient, events
from telethon.errors import (
    BotInlineDisabledError,
    BotMethodInvalidError,
    BotResponseTimeoutError,
    ChatSendInlineForbiddenError,
    MessageNotModifiedError,
    YouBlockedUserError,
)
from telethon.tl.functions.contacts import UnblockRequest

from . import state as _state
from .banner import BOT_VERSION
from .helpers import _fmt_uptime
from .safety import SAFETY, safety_line
from .store import DATA_DIR, load_store, save_store

log = logging.getLogger("userbot")

# ── Paths & Constants ─────────────────────────────────────────────────────
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WALL_DIR = os.path.join(REPO_ROOT, "assets", "menu_wallpapers")
CUSTOM_WALL_DIR = os.path.join(DATA_DIR, "menu_wallpapers")

DEFAULT_WALLPAPERS: List[Tuple[str, str]] = [
    ("wall_1.jpg", "Chibi Cat Nap"),
    ("wall_2.jpg", "Crimson Gaze"),
    ("wall_3.jpg", "Noir Aesthetic"),
    ("wall_4.jpg", "Starlit Flowers"),
]

MENU_STORE = "inline_menu"
SUDO_STORE = "sudo"
BC_STORE = "botcontroller"
MENU_SESSION_PATH = os.path.join(DATA_DIR, "menu_assistant")

CB_PREFIX = "sm:"          # guaranteed short prefix so callback_data <= 64 bytes
CB_MAX_BYTES = 64
PHOTO_CAPTION_LIMIT = 960  # Telegram photo caption hard cap = 1024
TEXT_MESSAGE_LIMIT = 3800  # Telegram text hard cap = 4096
CMDS_PER_PAGE = 9

WALL_MODES = ("next", "random", "fixed", "off")
CAPTION_MODES = ("clean", "title", "full")
COLOR_MODES = ("vivid", "crimson", "neon", "classic")

DEFAULT_CFG: Dict[str, Any] = {
    "token": "",
    "bot_id": 0,
    "bot_username": "",
    "mode": "auto",            # "dedicated" | "bc_slot" | "auto"
    "bc_slot": 0,
    "rows": 5,
    "cols": 2,
    "theme": "royal",          # "royal" | "cyber" | "compact"
    "color_mode": "vivid",     # "vivid" | "crimson" | "neon" | "classic"
    "caption_mode": "clean",   # "clean" | "title" | "full"
    "wall_mode": "next",       # "next" | "random" | "fixed" | "off"
    "wall_idx": 0,             # 0-based current index
    "wall_fixed": 0,           # 0-based index when wall_mode == "fixed"
    "wall_disabled_defaults": [],
    "wall_custom": [],         # [{"type":"file"|"url", "path"|"url": str, "label": str}]
    "pic": "",                 # legacy single-pic override (kept for .menupic compat)
    "title": "",               # optional custom header title
    "custom_icon": "👑",       # brand emoji/icon next to name
    "custom_sub": "",          # optional custom subtitle line
    "show_title": True,        # show/hide userbot name everywhere
    "show_version": True,      # show/hide vX.Y version everywhere
    "show_icon": True,         # show/hide brand emoji icon
    "show_owner": True,        # show/hide owner name/@handle
    "show_mods": True,         # show/hide plugin count
    "show_cmds": True,         # show/hide total command count
    "show_uptime": True,       # show/hide uptime
    "show_wall_idx": True,     # show/hide 🖼 #1/4 tag
    "show_shield": True,       # show/hide shield line
    "show_tagline": True,      # show/hide quote/tagline
    "show_caption": True,      # False = pure wallpaper + buttons (zero text!)
    "show_counts": True,       # show/hide (5) counts on buttons
    "auto_setinline": True,
}

# Privacy toggle key map: short_key -> (cfg_key, label)
PRIVACY_FIELDS: List[Tuple[str, str, str]] = [
    ("name",    "show_title",    "Name"),
    ("ver",     "show_version",  "Version"),
    ("icon",    "show_icon",     "Icon"),
    ("owner",   "show_owner",    "Owner"),
    ("mods",    "show_mods",     "Mods"),
    ("cmds",    "show_cmds",     "Cmds"),
    ("uptime",  "show_uptime",   "Uptime"),
    ("wall",    "show_wall_idx", "Wall #"),
    ("counts",  "show_counts",   "Counts"),
    ("shield",  "show_shield",   "Shield"),
    ("quote",   "show_tagline",  "Quote"),
    ("caption", "show_caption",  "Caption"),
]
_PRIVACY_MAP = {sk: ck for sk, ck, _ in PRIVACY_FIELDS}
_PRIVACY_ALIASES = {
    "title": "show_title", "botname": "show_title", "brand": "show_title",
    "version": "show_version", "v": "show_version",
    "emoji": "show_icon", "logo": "show_icon",
    "me": "show_owner", "user": "show_owner",
    "plugins": "show_mods", "modules": "show_mods", "mod": "show_mods",
    "commands": "show_cmds", "cmd": "show_cmds",
    "up": "show_uptime", "time": "show_uptime",
    "wallidx": "show_wall_idx", "wp": "show_wall_idx",
    "count": "show_counts", "badges": "show_counts", "nums": "show_counts",
    "safe": "show_shield", "safety": "show_shield",
    "tagline": "show_tagline", "sub": "show_tagline",
    "text": "show_caption", "cap": "show_caption",
}

PRESET_CONFIGS: Dict[str, Dict[str, Any]] = {
    "normal": {
        "show_title": True, "show_version": True, "show_icon": True,
        "show_owner": True, "show_mods": True, "show_cmds": True,
        "show_uptime": True, "show_wall_idx": True, "show_counts": True,
        "show_shield": True, "show_tagline": True, "show_caption": True,
        "caption_mode": "clean",
    },
    "minimal": {
        "show_title": True, "show_version": False, "show_icon": True,
        "show_owner": False, "show_mods": False, "show_cmds": False,
        "show_uptime": False, "show_wall_idx": False, "show_counts": False,
        "show_shield": False, "show_tagline": False, "show_caption": True,
        "caption_mode": "title",
    },
    "stealth": {
        "show_title": False, "show_version": False, "show_icon": False,
        "show_owner": False, "show_mods": False, "show_cmds": False,
        "show_uptime": False, "show_wall_idx": False, "show_counts": False,
        "show_shield": False, "show_tagline": False, "show_caption": False,
        "caption_mode": "title",
    },
    "brand": {
        "show_title": True, "show_version": False, "show_icon": True,
        "show_owner": False, "show_mods": False, "show_cmds": False,
        "show_uptime": False, "show_wall_idx": False, "show_counts": False,
        "show_shield": False, "show_tagline": True, "show_caption": True,
        "caption_mode": "title",
    },
}

# ── Small-Caps Typography ─────────────────────────────────────────────────
_SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ",
)


def _sc(text: str) -> str:
    return str(text).translate(_SMALL_CAPS_MAP)


# ── Categories (all 46 plugins covered + dynamic fallback) ────────────────
CATEGORIES: List[Tuple[str, str, str, str]] = [
    ("special",  "👑", "Special",      "sᴘᴇᴄɪᴀʟ"),
    ("ai_media", "🧠", "AI & Media",   "ᴀɪ & ᴍᴇᴅɪᴀ"),
    ("profile",  "👤", "Profile",      "ᴘʀᴏғɪʟᴇ"),
    ("admin",    "🛠", "Group Admin",  "ɢʀᴏᴜᴘ ᴀᴅᴍɪɴ"),
    ("utility",  "🔧", "Utility",      "ᴜᴛɪʟɪᴛʏ"),
    ("fun",      "🎉", "Fun & Games",  "ғᴜɴ & ɢᴀᴍᴇs"),
    ("mass",     "📨", "Mass Actions", "ᴍᴀss ᴀᴄᴛɪᴏɴs"),
    ("settings", "⚙️", "Settings",     "sᴇᴛᴛɪɴɢs"),
]
_CAT_MAP = {k: (emo, name, short) for k, emo, name, short in CATEGORIES}

_PLUGIN_CAT: Dict[str, str] = {
    "sukuna": "special", "farmer": "special", "raid": "special",
    "replyraid": "special", "victor": "special",
    "ai": "ai_media", "music": "ai_media", "web": "ai_media",
    "media": "ai_media", "stickers": "ai_media", "animations": "ai_media",
    "dp": "ai_media", "banner": "ai_media", "viewonce": "ai_media",
    "profile": "profile", "antipm": "profile", "afk": "profile",
    "idvault": "profile", "autoreact": "profile",
    "admin": "admin", "ubadmin": "admin", "mute": "admin",
    "tags": "admin", "events": "admin", "chat": "admin", "fastgc": "admin",
    "tools": "utility", "misc": "utility", "util": "utility",
    "net": "utility", "info": "utility", "texttools": "utility",
    "remind": "utility", "safety": "utility", "apis": "utility",
    "power": "utility", "maintenance": "utility",
    "fun": "fun", "party": "fun", "extra": "fun",
    "games": "fun", "prememoji": "fun",
    "spam": "mass", "spray": "mass", "botcontroller": "mass",
    "settings": "settings",
}

_TYPE_TO_CAT: Dict[str, str] = {
    "special": "special", "ai & media": "ai_media", "ai": "ai_media",
    "media": "ai_media", "profile": "profile", "group admin": "admin",
    "admin": "admin", "utility": "utility", "fun": "fun",
    "fun & games": "fun", "mass actions": "mass", "settings": "settings",
}

_MODULE_ICONS: Dict[str, str] = {
    "admin": "🛠", "afk": "😴", "ai": "🧠", "animations": "🎬", "antipm": "🛡",
    "apis": "🔌", "autoreact": "❤️", "banner": "🎨", "botcontroller": "🤖",
    "chat": "💬", "dp": "🖼", "events": "👋", "extra": "🌟", "farmer": "🎮",
    "fastgc": "⚡", "fun": "🎲", "games": "🕹", "idvault": "🔐", "info": "🔎",
    "maintenance": "🧰", "media": "📸", "misc": "🧩", "music": "🎵", "mute": "🔇",
    "net": "🌐", "party": "🎉", "power": "⚡", "prememoji": "✨", "profile": "👤",
    "raid": "⚔️", "remind": "⏰", "replyraid": "📡", "safety": "🛡",
    "settings": "⚙️", "spam": "📨", "spray": "💧", "stickers": "🩹",
    "sukuna": "👑", "tags": "🏷", "texttools": "🔤", "tools": "🔧",
    "ubadmin": "👮", "util": "🧷", "victor": "🏆", "viewonce": "👁", "web": "🌍",
}

_MENU_ORDER: List[str] = [
    "sukuna", "ai", "animations", "profile", "dp", "idvault", "prememoji",
    "admin", "ubadmin", "mute", "fastgc", "extra", "farmer", "fun", "games",
    "tools", "power", "media", "music", "stickers", "banner", "viewonce",
    "autoreact", "spam", "spray", "raid", "replyraid", "victor", "botcontroller",
    "settings", "maintenance", "chat", "events", "info", "apis", "net", "web",
    "misc", "party", "tags", "texttools", "util", "afk", "antipm", "remind",
    "safety",
]

# ── Themes ────────────────────────────────────────────────────────────────
THEMES: Dict[str, Dict[str, str]] = {
    "royal": {
        "label": "👑 ʀᴏʏᴀʟ",
        "top": "╔════════════════════════════╗",
        "bot": "╚════════════════════════════╝",
        "div": "──────────────────────────────",
        "head_l": "👑", "head_r": "👑", "badge": "✦",
        "tree_top": "╭─▸", "tree_mid": "├─▸", "tree_end": "╰─▸",
        "bullet": "▸", "dot": "·",
        "back": "« ʙᴀᴄᴋ", "home": "🏠 ʜᴏᴍᴇ", "close": "✖ ᴄʟᴏsᴇ",
        "prev": "◀", "next": "▶", "reopen": "✦ ʀᴇ-ᴏᴘᴇɴ ᴍᴇɴᴜ ✦",
    },
    "cyber": {
        "label": "⚡ ᴄʏʙᴇʀ",
        "top": "┌────────────────────────────┐",
        "bot": "└────────────────────────────┘",
        "div": "┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄",
        "head_l": "⚡", "head_r": "⚡", "badge": "◈",
        "tree_top": "┌▸", "tree_mid": "├▸", "tree_end": "└▸",
        "bullet": "›", "dot": "•",
        "back": "◂ ʙᴀᴄᴋ", "home": "⌂ ʜᴏᴍᴇ", "close": "✕ ᴄʟᴏsᴇ",
        "prev": "‹", "next": "›", "reopen": "◈ ᴏᴘᴇɴ ᴄᴏɴsᴏʟᴇ ◈",
    },
    "compact": {
        "label": "📱 ᴄᴏᴍᴘᴀᴄᴛ",
        "top": "━━━", "bot": "━━━", "div": "━━━━━━━━━━━━━━━━",
        "head_l": "✦", "head_r": "", "badge": "•",
        "tree_top": "•", "tree_mid": "•", "tree_end": "•",
        "bullet": "▪", "dot": "·",
        "back": "⬅", "home": "🏠", "close": "✖",
        "prev": "◀", "next": "▶", "reopen": "🔄 ᴏᴘᴇɴ",
    },
}

_SUKUNA_TAGLINES = [
    "Malevolent Shrine — every command at one tap.",
    "Stand proud. Your Domain is armed.",
    "Cleave. Dismantle. Execute.",
    "The King of Curses runs clean.",
]

# ── Runtime State & Caches ────────────────────────────────────────────────
_MENU_BOT_CLIENT: Optional[TelegramClient] = None
_MENU_BOT_META: Dict[str, Any] = {
    "username": "", "id": 0, "source": "", "bc_slot": 0, "is_dedicated": False,
}
_MENU_BOT_LOCK: Optional[asyncio.Lock] = None
_OWNER_CACHE: Dict[str, Any] = {"name": "Owner", "username": "", "id": 0, "ts": 0.0}
_LAST_PING_MS: Optional[int] = None
_PHOTO_CACHE: Dict[Tuple[int, str, float], Any] = {}  # (bot_id, path_or_url, mtime) -> InputPhoto


# ── Colored Button System (Bot API 9.4 / Telethon 1.42+) ──────────────────
_HAS_BTN_STYLE = "style" in inspect.signature(Button.inline).parameters

# Home category vivid color map (balanced crimson / blue / green aesthetic)
_VIVID_CAT_COLORS: Dict[str, str] = {
    "special": "danger",
    "ai_media": "primary",
    "profile": "primary",
    "admin": "success",
    "utility": "success",
    "fun": "primary",
    "mass": "danger",
    "settings": "primary",
}


def _color_style(role: str, cfg: Optional[Dict[str, Any]] = None, idx: int = 0) -> Optional[str]:
    """Return 'primary' | 'success' | 'danger' | None for EVERY button cleanly."""
    cm = (cfg or menu_cfg_load()).get("color_mode", "vivid")
    if cm not in COLOR_MODES:
        cm = "vivid"

    # Always semantic close/danger/on/off where appropriate
    if role == "close":
        return "danger"
    if role == "active":
        return "success" if cm == "crimson" else "primary"
    if role == "off":
        return "danger"
    if role == "on":
        return "success"

    if cm == "classic":
        return {
            "search": "primary", "stats": "success", "home": "primary",
            "back": "primary", "refresh": "success", "reopen": "primary",
            "cat:special": "primary",
        }.get(role)

    if cm == "crimson":
        if role in ("stats", "refresh", "wall", "page", "shuffle"):
            return "success"
        if role in ("search", "home", "back", "reopen"):
            return "primary"
        return "danger"  # ALL category, module, nav, utility buttons in fiery Sukuna crimson!

    if cm == "neon":
        if role.startswith("cat:"):
            return "primary" if idx % 2 == 0 else "success"
        if role in ("mod", "nav"):
            return "primary" if idx % 2 == 0 else "success"
        return {
            "search": "primary", "stats": "success", "all": "primary",
            "wall": "success", "theme": "primary", "info": "success",
            "back": "primary", "home": "success", "page": "success",
            "refresh": "success", "shuffle": "primary", "lock": "primary",
            "mode": "success", "cap": "primary", "reopen": "primary",
            "tasks": "primary", "dim": "primary", "counts_on": "success",
            "counts_off": "danger", "color": "primary", "opt": "primary",
        }.get(role, "primary" if idx % 2 == 0 else "success")

    # Default: "vivid" — EVERY button richly colored!
    if role.startswith("cat:"):
        ck = role.split(":", 1)[1]
        return _VIVID_CAT_COLORS.get(ck, "primary")
    if role == "mod":
        return ("primary", "success", "danger")[idx % 3]
    if role == "nav":
        return "primary"
    return {
        "search": "primary", "stats": "success", "all": "primary",
        "wall": "success", "theme": "primary", "info": "success",
        "back": "primary", "home": "success", "page": "success",
        "refresh": "success", "shuffle": "success", "lock": "danger",
        "mode": "success", "cap": "primary", "reopen": "primary",
        "tasks": "danger", "dim": "primary", "color": "primary",
        "opt": "success" if idx % 2 else "primary",
    }.get(role, "primary")


def _btn(text: str, data: bytes, style: Optional[str] = None):
    if _HAS_BTN_STYLE and style in ("primary", "success", "danger"):
        return Button.inline(text, data=data, style=style)
    return Button.inline(text, data=data)


def _btn_switch(text: str, query: str = "", same_peer: bool = True, style: Optional[str] = None):
    if _HAS_BTN_STYLE and style in ("primary", "success", "danger"):
        return Button.switch_inline(text, query=query, same_peer=same_peer, style=style)
    return Button.switch_inline(text, query=query, same_peer=same_peer)


def _cb(payload: str) -> bytes:
    full = f"{CB_PREFIX}{payload}".encode("utf-8")
    if len(full) > CB_MAX_BYTES:
        raise ValueError(f"callback_data exceeds {CB_MAX_BYTES} bytes: {full!r}")
    return full


def _chunk(items: list, size: int) -> list:
    return [items[i : i + size] for i in range(0, len(items), size)]


# ── Config Load / Save ────────────────────────────────────────────────────
def menu_cfg_load() -> Dict[str, Any]:
    raw = load_store(MENU_STORE)
    cfg = copy.deepcopy(DEFAULT_CFG)
    if isinstance(raw, dict):
        cfg.update(copy.deepcopy(raw))
    cfg["rows"] = max(2, min(8, int(cfg.get("rows") or 5)))
    cfg["cols"] = max(1, min(3, int(cfg.get("cols") or 2)))
    if cfg.get("theme") not in THEMES:
        cfg["theme"] = "royal"
    if cfg.get("color_mode") not in COLOR_MODES:
        cfg["color_mode"] = "vivid"
    if cfg.get("caption_mode") not in CAPTION_MODES:
        cfg["caption_mode"] = "clean"
    if cfg.get("wall_mode") not in WALL_MODES:
        cfg["wall_mode"] = "next"
    if cfg.get("mode") not in ("dedicated", "bc_slot", "auto"):
        cfg["mode"] = "auto"
    cfg["pic"] = str(cfg.get("pic") or "").strip()
    cfg["title"] = str(cfg.get("title") or "").strip()
    cfg["custom_icon"] = str(cfg.get("custom_icon") if cfg.get("custom_icon") is not None else "👑").strip()
    cfg["custom_sub"] = str(cfg.get("custom_sub") or "").strip()
    for _sk, ck, _lbl in PRIVACY_FIELDS:
        cfg[ck] = bool(cfg.get(ck, True))
    cfg["auto_setinline"] = bool(cfg.get("auto_setinline", True))
    if not isinstance(cfg.get("wall_disabled_defaults"), list):
        cfg["wall_disabled_defaults"] = []
    if not isinstance(cfg.get("wall_custom"), list):
        cfg["wall_custom"] = []
    cfg["wall_idx"] = int(cfg.get("wall_idx") or 0)
    cfg["wall_fixed"] = int(cfg.get("wall_fixed") or 0)
    return cfg


def menu_cfg_save(cfg: Dict[str, Any]) -> bool:
    return save_store(MENU_STORE, cfg)


def _theme(cfg: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    c = cfg if cfg is not None else menu_cfg_load()
    return THEMES.get(c.get("theme", "royal"), THEMES["royal"])


def _title(cfg: Optional[Dict[str, Any]] = None) -> str:
    c = cfg if cfg is not None else menu_cfg_load()
    t = (c.get("title") or "").strip()
    return t if t else "SUKUNA-X DOMAIN"


# ── Shared Global Branding Helpers (used by core/ui.py & maintenance.py) ──
def brand_name(cfg: Optional[Dict[str, Any]] = None, fallback: str = "") -> str:
    """Return userbot display name, or empty string/fallback when hidden."""
    c = cfg if cfg is not None else menu_cfg_load()
    if not c.get("show_title", True):
        return fallback
    return _title(c)


def brand_icon(cfg: Optional[Dict[str, Any]] = None, default_icon: str = "👑") -> str:
    c = cfg if cfg is not None else menu_cfg_load()
    if not c.get("show_icon", True):
        return ""
    ic = (c.get("custom_icon") or "").strip()
    return ic if ic else default_icon


def brand_version(cfg: Optional[Dict[str, Any]] = None) -> str:
    c = cfg if cfg is not None else menu_cfg_load()
    if not c.get("show_version", True):
        return ""
    return f"v{BOT_VERSION}"


def apply_brand_preset(preset: str, cfg: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
    p = preset.strip().lower()
    if p not in PRESET_CONFIGS:
        return False, cfg if cfg is not None else menu_cfg_load()
    c = cfg if cfg is not None else menu_cfg_load()
    c.update(PRESET_CONFIGS[p])
    menu_cfg_save(c)
    return True, c


def resolve_privacy_key(name: str) -> Optional[str]:
    low = name.strip().lower()
    if low in _PRIVACY_MAP:
        return _PRIVACY_MAP[low]
    return _PRIVACY_ALIASES.get(low)


def _is_valid_pic_url(url: str) -> bool:
    return bool(url) and bool(re.match(r"^https?://\S+$", url.strip(), re.I))


def _esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=False)


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 2)].rstrip() + "…"


# ── Wallpaper Pool & Rotation Engine ──────────────────────────────────────
def list_wallpapers(cfg: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Return ordered active wallpaper entries: defaults (not disabled) + custom."""
    c = cfg if cfg is not None else menu_cfg_load()
    disabled = set(str(x) for x in (c.get("wall_disabled_defaults") or []))
    items: List[Dict[str, Any]] = []

    for fname, label in DEFAULT_WALLPAPERS:
        if fname in disabled:
            continue
        fp = os.path.join(DEFAULT_WALL_DIR, fname)
        if os.path.isfile(fp):
            items.append({"type": "file", "path": fp, "label": label, "source": "default", "id": fname})

    for entry in (c.get("wall_custom") or []):
        if not isinstance(entry, dict):
            continue
        et = entry.get("type")
        if et == "file":
            p = str(entry.get("path") or "")
            if p and os.path.isfile(p):
                items.append({"type": "file", "path": p, "label": str(entry.get("label") or os.path.basename(p)), "source": "custom", "raw": entry})
        elif et == "url":
            u = str(entry.get("url") or "")
            if _is_valid_pic_url(u):
                items.append({"type": "url", "url": u, "label": str(entry.get("label") or "Custom URL"), "source": "url", "raw": entry})

    # Legacy single .menupic URL compatibility (only if not already in custom list)
    legacy = str(c.get("pic") or "").strip()
    if _is_valid_pic_url(legacy) and not any(x.get("url") == legacy for x in items):
        items.append({"type": "url", "url": legacy, "label": "Banner URL", "source": "legacy"})
    return items


def select_wallpaper(
    cfg: Optional[Dict[str, Any]] = None,
    *,
    advance: bool = False,
    step: int = 0,
    shuffle: bool = False,
    no_pic: bool = False,
) -> Tuple[Optional[Dict[str, Any]], int, int]:
    """Return (entry|None, 0-based index, total count). Saves updated idx when changed."""
    if no_pic:
        return None, 0, 0
    c = cfg if cfg is not None else menu_cfg_load()
    if c.get("wall_mode") == "off":
        return None, 0, 0
    pool = list_wallpapers(c)
    if not pool:
        return None, 0, 0
    total = len(pool)
    cur = int(c.get("wall_idx") or 0) % total
    mode = c.get("wall_mode", "next")

    if shuffle:
        if total > 1:
            choices = [i for i in range(total) if i != cur]
            idx = random.choice(choices)
        else:
            idx = 0
        c["wall_idx"] = idx
        menu_cfg_save(c)
    elif step != 0:
        idx = (cur + step) % total
        c["wall_idx"] = idx
        if mode == "fixed":
            c["wall_fixed"] = idx
        menu_cfg_save(c)
    elif advance:
        if mode == "fixed":
            idx = int(c.get("wall_fixed") or 0) % total
        elif mode == "random":
            if total > 1:
                choices = [i for i in range(total) if i != cur]
                idx = random.choice(choices)
            else:
                idx = 0
        else:  # "next"
            idx = (cur + 1) % total
        c["wall_idx"] = idx
        menu_cfg_save(c)
    else:
        idx = (int(c.get("wall_fixed") or 0) % total) if mode == "fixed" else cur

    return pool[idx], idx, total


def _wall_file_or_url(entry: Optional[Dict[str, Any]]) -> Optional[str]:
    if not entry:
        return None
    if entry.get("type") == "file":
        return entry.get("path")
    return entry.get("url")


async def _get_photo_media(bot_client, entry: Optional[Dict[str, Any]]):
    """Upload wallpaper once per bot and cache its Telethon InputPhoto for instant .menu."""
    target = _wall_file_or_url(entry)
    if not target:
        return None
    bot_id = int(_MENU_BOT_META.get("id") or 0)
    mtime = 0.0
    if entry and entry.get("type") == "file":
        try:
            mtime = os.path.getmtime(target)
        except OSError:
            return None
    key = (bot_id, target, mtime)
    if key in _PHOTO_CACHE:
        return _PHOTO_CACHE[key]
    # Real Telethon bot client: upload via UploadMediaRequest(InputPeerSelf) and cache InputPhoto
    if hasattr(bot_client, "_file_to_media") and entry and entry.get("type") == "file":
        try:
            from telethon import functions as _tlfuncs, utils as _tlutils
            from telethon.tl import types as _tltypes
            _, media, _ = await bot_client._file_to_media(target, allow_cache=True, as_image=True)
            if isinstance(media, _tltypes.InputPhoto):
                _PHOTO_CACHE[key] = media
                return media
            r = await bot_client(_tlfuncs.messages.UploadMediaRequest(
                _tltypes.InputPeerSelf(), media=media
            ))
            ip = _tlutils.get_input_photo(r.photo)
            _PHOTO_CACHE[key] = ip
            return ip
        except Exception as e:
            log.warning("[inline_menu] photo pre-upload failed for %s (%s) — passing path directly", os.path.basename(target), e)
    return target


def _resolve_pinterest_url(url: str) -> str:
    """Resolve pin.it / pinterest.com links to direct i.pinimg.com image URL."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        final_u = resp.geturl()
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if ctype.startswith("image/"):
            return final_u
        body = resp.read(320_000).decode("utf-8", "ignore")
    og = re.findall(r'property=["\']og:image["\']\s+content=["\']([^"\']+)["\']', body)
    if not og:
        og = re.findall(r'content=["\']([^"\']+)["\']\s+property=["\']og:image["\']', body)
    if og and _is_valid_pic_url(og[0]):
        return og[0]
    pinimgs = re.findall(
        r'https://i\.pinimg\.com/(?:originals|1200x|736x|564x)/[A-Za-z0-9/_-]+\.(?:jpg|jpeg|png|webp)',
        body,
    )
    if pinimgs:
        return pinimgs[0]
    raise ValueError("Could not extract an image URL from that Pinterest link.")


def _download_and_save_wallpaper(url: str, label: str = "") -> Tuple[str, str]:
    """Download URL (supports Pinterest short links!) and save as clean RGB JPEG."""
    os.makedirs(CUSTOM_WALL_DIR, exist_ok=True)
    target = url.strip()
    if re.search(r"(?:pin\.it|pinterest\.)", target, re.I):
        target = _resolve_pinterest_url(target)
    req = urllib.request.Request(target, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = resp.read(12_000_000)
    if not data:
        raise ValueError("Downloaded empty file.")
    fname = f"wall_{int(time.time())}_{random.randint(100, 999)}.jpg"
    out_path = os.path.join(CUSTOM_WALL_DIR, fname)
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
        if max(img.size) > 1600:
            img.thumbnail((1600, 1600))
        img.save(out_path, "JPEG", quality=92, optimize=True)
    except ImportError:
        with open(out_path, "wb") as fh:
            fh.write(data)
    return out_path, (label or f"Custom {fname[-7:-4]}")


# ── Security: Owner + Sudo Allowlist ──────────────────────────────────────
def _sudo_ids() -> set:
    data = load_store(SUDO_STORE)
    users = data.get("users") if isinstance(data, dict) else None
    out = set()
    for u in (users or []):
        try:
            out.add(int(u))
        except (TypeError, ValueError):
            pass
    return out


def _is_allowed_user(user_id: Optional[int]) -> bool:
    if not user_id:
        return False
    owner_id = int(_state.OWNER_ID or 0)
    if owner_id and int(user_id) == owner_id:
        return True
    return int(user_id) in _sudo_ids()


# ── Registry Helpers ──────────────────────────────────────────────────────
def _ordered_modules() -> List[Tuple[str, Dict[str, Any]]]:
    reg = _state.command_registry or {}
    return sorted(
        reg.items(),
        key=lambda x: (_MENU_ORDER.index(x[0]) if x[0] in _MENU_ORDER else 999, x[0]),
    )


def _module_icon(name: str) -> str:
    return _MODULE_ICONS.get(name, "📦")


def _module_cat(name: str) -> str:
    if name in _PLUGIN_CAT:
        return _PLUGIN_CAT[name]
    meta = (_state.command_registry or {}).get(name) or {}
    t = str(meta.get("type") or "").strip().lower()
    return _TYPE_TO_CAT.get(t, "utility")


def _modules_by_cat() -> Dict[str, List[Tuple[str, Dict[str, Any]]]]:
    buckets: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {k: [] for k, *_ in CATEGORIES}
    for name, meta in _ordered_modules():
        buckets.setdefault(_module_cat(name), []).append((name, meta))
    return buckets


def _total_commands() -> int:
    return sum(len((m or {}).get("commands", [])) for m in (_state.command_registry or {}).values())


def _cat_command_count(mods: List[Tuple[str, Dict[str, Any]]]) -> int:
    return sum(len((m or {}).get("commands", [])) for _, m in mods)


def _module_index(name: str) -> int:
    for idx, (mname, _) in enumerate(_ordered_modules()):
        if mname == name:
            return idx
    return -1


def _module_by_index(idx: int) -> Optional[Tuple[str, Dict[str, Any]]]:
    mods = _ordered_modules()
    if 0 <= idx < len(mods):
        return mods[idx]
    return None


def _fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


def _owner_label() -> str:
    name = _esc(_OWNER_CACHE.get("name") or "Owner")
    uname = _OWNER_CACHE.get("username") or ""
    return f"{name} (@{_esc(uname)})" if uname else name


async def _refresh_owner_cache(client) -> None:
    now = time.time()
    if _OWNER_CACHE["id"] and (now - _OWNER_CACHE["ts"]) < 300:
        return
    try:
        me = await client.get_me()
        if me:
            _OWNER_CACHE["id"] = int(getattr(me, "id", 0) or 0)
            _OWNER_CACHE["name"] = getattr(me, "first_name", None) or "Owner"
            _OWNER_CACHE["username"] = getattr(me, "username", None) or ""
            _OWNER_CACHE["ts"] = now
            if _OWNER_CACHE["id"] and not _state.OWNER_ID:
                _state.OWNER_ID = _OWNER_CACHE["id"]
    except Exception:
        pass


# ── View Builders (ALL buttons colored!) ──────────────────────────────────
def _header_block(th: Dict[str, str], title: str, subtitle: str = "") -> str:
    hl = th["head_l"]
    hr = f"  {th['head_r']}" if th["head_r"] else ""
    if th is THEMES["compact"]:
        out = f"<b>{hl} {_esc(title)}{' ' + th['head_r'] if th['head_r'] else ''}</b>"
        if subtitle:
            out += f" <i>({subtitle})</i>"
        return out + f"\n{th['div']}"
    lines = [th["top"], f"   <b>{hl}  {_esc(title)}{hr}</b>"]
    if subtitle:
        lines.append(f"      {th['badge']} <i>{subtitle}</i> {th['badge']}")
    lines.append(th["bot"])
    return "\n".join(lines)


def _compose_home_caption(c: Dict[str, Any], th: Dict[str, str], *, is_photo: bool) -> str:
    """Build home caption respecting EVERY brand/hide toggle with zero orphan dots."""
    if is_photo and not c.get("show_caption", True):
        return ""
    b_name = brand_name(c)
    b_icon = brand_icon(c, th["head_l"]) if b_name else (brand_icon(c, th["head_l"]) if c.get("show_icon", True) else "")
    b_ver = brand_version(c)
    custom_sub = (c.get("custom_sub") or "").strip()
    total_mods = len(_state.command_registry or {})
    total_cmds = _total_commands()
    uptime = _fmt_uptime(time.time() - _state.START_TIME)
    pool = list_wallpapers(c)
    w_total = len(pool)
    w_pos = (int(c.get("wall_idx") or 0) % w_total) + 1 if w_total else 0
    cap_mode = c.get("caption_mode", "clean")

    # Line 1: header (icon + name + version)
    head_parts = []
    if b_icon and b_name:
        head_parts.append(f"<b>{b_icon}  {_esc(b_name)}</b>")
    elif b_name:
        head_parts.append(f"<b>{_esc(b_name)}</b>")
    elif b_icon:
        head_parts.append(f"<b>{b_icon}</b>")
    if b_ver:
        head_parts.append(f"<i>{_esc(b_ver)}</i>")
    head_line = "  ".join(head_parts)

    # Line 2: compact metrics
    metric_parts = []
    if c.get("show_mods", True):
        metric_parts.append(f"<code>{total_mods}</code> mods")
    if c.get("show_cmds", True):
        metric_parts.append(f"<code>{total_cmds}</code> cmds")
    if c.get("show_uptime", True):
        metric_parts.append(f"⏱ <code>{uptime}</code>")
    if is_photo and w_total and c.get("show_wall_idx", True):
        metric_parts.append(f"🖼 <code>#{w_pos}/{w_total}</code>")
    metrics_line = f" {th['dot']} ".join(metric_parts)

    # Ultra-clean photo title mode
    if is_photo and cap_mode == "title":
        lines = []
        if head_line:
            w_tag = f"  {th['badge']} <i>#{w_pos}/{w_total}</i>" if (w_total and c.get("show_wall_idx", True)) else ""
            lines.append(f"{head_line}{w_tag}")
        elif w_total and c.get("show_wall_idx", True):
            lines.append(f"<i>{th['badge']} #{w_pos}/{w_total}</i>")
        if custom_sub and c.get("show_tagline", True):
            lines.append(f"<i>{_esc(_clip(custom_sub, 80))}</i>")
        return "\n".join(lines)

    # Clean 2-line default photo mode
    if is_photo and cap_mode == "clean":
        lines = []
        if head_line:
            lines.append(head_line)
        if metrics_line:
            lines.append(metrics_line)
        if custom_sub and c.get("show_tagline", True):
            lines.append(f"<i>{th['bullet']} {_esc(_clip(custom_sub, 80))}</i>")
        return "\n".join(lines)

    # Compact text mode
    if th is THEMES["compact"]:
        lines = []
        if head_line:
            lines.append(head_line + f"\n{th['div']}")
        if metrics_line:
            lines.append(metrics_line)
        if c.get("show_shield", True):
            lines.append(f"🛡 <code>{_esc(safety_line())}</code>")
        if custom_sub and c.get("show_tagline", True):
            lines.append(f"<i>{_esc(_clip(custom_sub, 80))}</i>")
        return "\n".join(lines)

    # Full classic box mode
    lines = []
    if b_name:
        sub_label = f"{b_ver}  PHANTOM" if b_ver else ""
        lines.append(_header_block(th, b_name, sub_label))
    elif b_ver:
        lines.append(f"<b>{b_icon or th['badge']}  {_esc(b_ver)}</b>\n{th['div']}")

    info_rows = []
    if c.get("show_owner", True):
        info_rows.append(f"👤 <b>Owner</b>    : {_owner_label()}")
    if c.get("show_mods", True):
        info_rows.append(f"🧩 <b>Plugins</b>  : <code>{total_mods}</code> modules")
    if c.get("show_cmds", True):
        info_rows.append(f"⌨️ <b>Commands</b> : <code>{total_cmds}</code> cmds")
    if c.get("show_uptime", True):
        info_rows.append(f"⏱ <b>Uptime</b>   : <code>{uptime}</code>")
    if c.get("show_shield", True):
        info_rows.append(f"🛡 <b>Shield</b>   : <code>{_esc(safety_line())}</code>")
    for idx_r, row_txt in enumerate(info_rows):
        branch = th["tree_top"] if idx_r == 0 else (th["tree_end"] if idx_r == len(info_rows) - 1 else th["tree_mid"])
        lines.append(f"{branch} {row_txt}")

    if c.get("show_tagline", True):
        quote = custom_sub if custom_sub else random.choice(_SUKUNA_TAGLINES)
        if lines:
            lines.append(th["div"])
        lines.append(f"<i>{th['bullet']} {_esc(quote)}</i>")
    return "\n".join(lines)


def build_home_view(cfg: Optional[Dict[str, Any]] = None, *, is_photo: bool = False):
    """Flagship .menu home view — wallpaper + total brand/hide control + ALL colored buttons!"""
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    buckets = _modules_by_cat()
    text = _compose_home_caption(c, th, is_photo=is_photo)

    # Category buttons (2 cols, ALL colored!)
    cat_btns = []
    for idx, (key, emo, _name, short) in enumerate(CATEGORIES):
        mods = buckets.get(key) or []
        if not mods:
            continue
        label = f"{emo} {short} ({len(mods)})" if c["show_counts"] else f"{emo} {short}"
        cat_btns.append(_btn(label, _cb(f"c:{key}:0"), style=_color_style(f"cat:{key}", c, idx)))
    rows = _chunk(cat_btns, 2)

    # Premium ALL-colored utility rows (16/16 colored!)
    rows.append([
        _btn_switch("🔍 sᴇᴀʀᴄʜ", query="s ", same_peer=True, style=_color_style("search", c)),
        _btn("📊 sᴛᴀᴛs", _cb("s"), style=_color_style("stats", c)),
    ])
    rows.append([
        _btn("📦 ᴀʟʟ ᴍᴏᴅs", _cb("a:0"), style=_color_style("all", c)),
        _btn("🖼 ᴡᴀʟʟᴘᴀᴘᴇʀs", _cb("w"), style=_color_style("wall", c)),
    ])
    rows.append([
        _btn("🎨 ᴛʜᴇᴍᴇ", _cb("th"), style=_color_style("theme", c)),
        _btn("🥷 ʜɪᴅᴇ", _cb("p"), style=_color_style("lock", c)),
        _btn("⚡ ɪɴғᴏ", _cb("i"), style=_color_style("info", c)),
    ])
    rows.append([_btn(th["close"], _cb("x"), style=_color_style("close", c))])

    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip(text, limit), rows


def build_home_text_fallback(cfg: Optional[Dict[str, Any]] = None, note: str = "") -> str:
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    b_name = brand_name(c)
    b_icon = brand_icon(c, th["head_l"])
    b_ver = brand_version(c)
    buckets = _modules_by_cat()
    lines = []
    if b_name:
        lines += [
            th["top"],
            f"   {b_icon}  {b_name}".strip(),
        ]
        if b_ver:
            lines.append(f"      {th['badge']} {b_ver} {th['badge']}")
        lines.append(th["bot"])
    elif b_ver:
        lines.append(f"{b_icon or th['badge']} {b_ver}")
    if c.get("show_mods", True):
        lines.append(f"{th['tree_top']} Plugins  : {len(_state.command_registry or {})} modules")
    if c.get("show_cmds", True):
        lines.append(f"{th['tree_mid']} Commands : {_total_commands()} cmds")
    if c.get("show_uptime", True):
        lines.append(f"{th['tree_mid']} Uptime   : {_fmt_uptime(time.time() - _state.START_TIME)}")
    if c.get("show_shield", True):
        lines.append(f"{th['tree_end']} Shield   : {safety_line()}")
    lines.append(th["div"])
    for key, emo, name, _short in CATEGORIES:
        mods = buckets.get(key) or []
        if not mods:
            continue
        mod_list = "  ".join(f"`{m}`" for m, _ in mods[:6])
        more = f" +{len(mods) - 6}" if len(mods) > 6 else ""
        lines.append(f"{emo} **{name}** ({len(mods)}): {mod_list}{more}")
    lines += [
        th["div"],
        f"{th['bullet']} `.help <module>` details · `.help <word>` search",
        f"{th['bullet']} `.menubot auto` — enable live inline buttons!",
        f"{th['bullet']} `.menuwall` — manage wallpapers & rotation",
    ]
    if note:
        lines.append(f"\nℹ️ _{note}_")
    return _clip("\n".join(lines), TEXT_MESSAGE_LIMIT)


def _nav_row(prefix: str, page: int, pages: int, th: Dict[str, str], c: Dict[str, Any]) -> List[Any]:
    if pages <= 1:
        return []
    nav_st = _color_style("nav", c)
    pg_st = _color_style("page", c)
    return [
        _btn("⏮", _cb(f"{prefix}:0"), style=nav_st) if page > 0 else _btn("·", _cb("n"), style=nav_st),
        _btn(th["prev"], _cb(f"{prefix}:{page - 1}"), style=nav_st) if page > 0 else _btn("·", _cb("n"), style=nav_st),
        _btn(f"📄 {page + 1}/{pages}", _cb("n"), style=pg_st),
        _btn(th["next"], _cb(f"{prefix}:{page + 1}"), style=nav_st) if page + 1 < pages else _btn("·", _cb("n"), style=nav_st),
        _btn("⏭", _cb(f"{prefix}:{pages - 1}"), style=nav_st) if page + 1 < pages else _btn("·", _cb("n"), style=nav_st),
    ]


def build_category_view(
    cat_key: str,
    page: int = 0,
    cfg: Optional[Dict[str, Any]] = None,
    *,
    is_photo: bool = False,
):
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    if cat_key not in _CAT_MAP:
        return build_home_view(c, is_photo=is_photo)
    emo, name, _short = _CAT_MAP[cat_key]
    mods = _modules_by_cat().get(cat_key) or []
    per_page = max(1, c["rows"] * c["cols"])
    pages = max(1, (len(mods) + per_page - 1) // per_page)
    page = max(0, min(page, pages - 1))
    chunk = mods[page * per_page : (page + 1) * per_page]

    text = (
        f"<b>{emo}  {_esc(name.upper())}</b>  {th['dot']}  <code>{len(mods)}</code> mods\n"
        f"<code>{_cat_command_count(mods)}</code> cmds {th['dot']} Page <code>{page + 1}/{pages}</code>"
    )
    if not is_photo:
        text = (
            f"{_header_block(th, f'{emo} {name.upper()}', f'{len(mods)} modules')}\n"
            f"{th['tree_top']} ⌨️ <b>Commands</b> : <code>{_cat_command_count(mods)}</code>\n"
            f"{th['tree_end']} 📄 <b>Page</b>     : <code>{page + 1}/{pages}</code>\n"
            f"{th['div']}\n"
            f"<i>{th['bullet']} Tap a module to view its commands.</i>"
        )

    mod_btns = []
    for i, (mname, meta) in enumerate(chunk):
        icon = _module_icon(mname)
        cnt = len((meta or {}).get("commands", []))
        short_name = _sc(mname[:12])
        lbl = f"{icon} {short_name} {th['dot']} {cnt}" if c["show_counts"] else f"{icon} {short_name}"
        idx = _module_index(mname)
        mod_btns.append(_btn(lbl, _cb(f"m:{idx}:0:{cat_key}:{page}"), style=_color_style("mod", c, i)))
    rows = _chunk(mod_btns, c["cols"])

    nav = _nav_row(f"c:{cat_key}", page, pages, th, c)
    if nav:
        rows.append(nav)
    rows.append([
        _btn(th["home"], _cb("h"), style=_color_style("home", c)),
        _btn_switch("🔍 sᴇᴀʀᴄʜ", query="s ", same_peer=True, style=_color_style("search", c)),
        _btn(th["close"], _cb("x"), style=_color_style("close", c)),
    ])
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip(text, limit), rows


def build_all_modules_view(
    page: int = 0,
    cfg: Optional[Dict[str, Any]] = None,
    *,
    is_photo: bool = False,
):
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    mods = _ordered_modules()
    per_page = max(1, c["rows"] * c["cols"])
    pages = max(1, (len(mods) + per_page - 1) // per_page)
    page = max(0, min(page, pages - 1))
    chunk = mods[page * per_page : (page + 1) * per_page]

    text = (
        f"<b>📦  ALL MODULES</b>  {th['dot']}  <code>{len(mods)}</code> plugins\n"
        f"<code>{_total_commands()}</code> cmds {th['dot']} Page <code>{page + 1}/{pages}</code>"
    )
    if not is_photo:
        text = (
            f"{_header_block(th, '📦 ALL MODULES', f'{len(mods)} plugins')}\n"
            f"{th['tree_top']} ⌨️ <b>Total Cmds</b> : <code>{_total_commands()}</code>\n"
            f"{th['tree_end']} 📄 <b>Page</b>       : <code>{page + 1}/{pages}</code>\n"
            f"{th['div']}\n"
            f"<i>{th['bullet']} Sorted by priority {th['dot']} tap any module.</i>"
        )

    mod_btns = []
    for i, (mname, meta) in enumerate(chunk):
        icon = _module_icon(mname)
        cnt = len((meta or {}).get("commands", []))
        short_name = _sc(mname[:12])
        lbl = f"{icon} {short_name} ({cnt})" if c["show_counts"] else f"{icon} {short_name}"
        idx = _module_index(mname)
        mod_btns.append(_btn(lbl, _cb(f"m:{idx}:0:all:{page}"), style=_color_style("mod", c, i)))
    rows = _chunk(mod_btns, c["cols"])

    nav = _nav_row("a", page, pages, th, c)
    if nav:
        rows.append(nav)
    rows.append([
        _btn(th["home"], _cb("h"), style=_color_style("home", c)),
        _btn_switch("🔍 sᴇᴀʀᴄʜ", query="s ", same_peer=True, style=_color_style("search", c)),
        _btn(th["close"], _cb("x"), style=_color_style("close", c)),
    ])
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip(text, limit), rows


def build_module_view(
    mod_idx: int,
    m_page: int = 0,
    back_cat: str = "all",
    back_page: int = 0,
    cfg: Optional[Dict[str, Any]] = None,
    *,
    is_photo: bool = False,
):
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    pair = _module_by_index(mod_idx)
    if pair is None:
        return build_home_view(c, is_photo=is_photo)
    mname, meta = pair
    icon = _module_icon(mname)
    cat_key = _module_cat(mname)
    cat_emo, cat_name, _ = _CAT_MAP.get(cat_key, ("📦", "General", "ɢᴇɴᴇʀᴀʟ"))
    cmds = list((meta or {}).get("commands", []))
    desc = str((meta or {}).get("description") or mname)

    per_page = 6 if is_photo else CMDS_PER_PAGE
    pages = max(1, (len(cmds) + per_page - 1) // per_page)
    m_page = max(0, min(m_page, pages - 1))
    chunk = cmds[m_page * per_page : (m_page + 1) * per_page]

    if is_photo:
        lines = [
            f"<b>{icon}  {_esc(mname.upper())}</b>  <i>({cat_emo} {cat_name} {th['dot']} {m_page + 1}/{pages})</i>",
            th["div"],
        ]
    else:
        lines = [
            _header_block(th, f"{icon} {mname.upper()}", f"{cat_emo} {cat_name}"),
            f"{th['tree_top']} <b>About</b> : <i>{_esc(_clip(desc, 60))}</i>",
            f"{th['tree_end']} <b>Cmds</b>  : <code>{len(cmds)}</code> {th['dot']} Page <code>{m_page + 1}/{pages}</code>",
            th["div"],
        ]
    if not chunk:
        lines.append(f"<i>{th['bullet']} No commands registered in this module.</i>")
    else:
        desc_cap = 55 if is_photo else 110
        for cmd, htxt in chunk:
            lines.append(f"{th['bullet']} <code>{_esc(cmd)}</code> — {_esc(_clip(str(htxt), desc_cap))}")

    rows = []
    if pages > 1:
        nav_st = _color_style("nav", c)
        pg_st = _color_style("page", c)
        rows.append([
            _btn(th["prev"], _cb(f"m:{mod_idx}:{m_page - 1}:{back_cat}:{back_page}"), style=nav_st) if m_page > 0 else _btn("·", _cb("n"), style=nav_st),
            _btn(f"📄 {m_page + 1}/{pages}", _cb("n"), style=pg_st),
            _btn(th["next"], _cb(f"m:{mod_idx}:{m_page + 1}:{back_cat}:{back_page}"), style=nav_st) if m_page + 1 < pages else _btn("·", _cb("n"), style=nav_st),
        ])

    back_data = _cb(f"a:{back_page}") if back_cat == "all" else _cb(f"c:{back_cat}:{back_page}")
    rows.append([
        _btn(th["back"], back_data, style=_color_style("back", c)),
        _btn(th["home"], _cb("h"), style=_color_style("home", c)),
        _btn(th["close"], _cb("x"), style=_color_style("close", c)),
    ])
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip("\n".join(lines), limit), rows


def build_stats_view(cfg: Optional[Dict[str, Any]] = None, *, is_photo: bool = False):
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    uptime = _fmt_uptime(time.time() - _state.START_TIME)
    active_tasks = sum(1 for t in (_state.stop_processes or {}).values() if not t.done())
    ping_txt = f"{_LAST_PING_MS} ms" if _LAST_PING_MS is not None else "live"
    b_ver = brand_version(c)

    head = (
        f"<b>📊  LIVE DASHBOARD</b>" + (f"  <i>{_esc(b_ver)}</i>" if b_ver else "")
        if is_photo
        else _header_block(th, "📊 LIVE DASHBOARD", b_ver)
    )
    lines = [
        head,
        f"{th['tree_top']} 🟢 <b>Status</b>  : ONLINE &amp; ARMED",
        f"{th['tree_mid']} 🏓 <b>Ping</b>    : <code>{ping_txt}</code>" + (f" {th['dot']} ⏱ <code>{uptime}</code>" if c.get("show_uptime", True) else ""),
    ]
    if c.get("show_mods", True) or c.get("show_cmds", True):
        parts_mc = []
        if c.get("show_mods", True):
            parts_mc.append(f"<code>{len(_state.command_registry or {})}</code> mods")
        if c.get("show_cmds", True):
            parts_mc.append(f"<code>{_total_commands()}</code> cmds")
        lines.append(f"{th['tree_mid']} 🧩 <b>Plugins</b> : " + f" {th['dot']} ".join(parts_mc))
    lines.append(f"{th['tree_mid']} 🧵 <b>Tasks</b>   : <code>{active_tasks}</code> running")
    if c.get("show_shield", True):
        lines.append(f"{th['tree_mid']} 🛡 <b>Shield</b>  : <code>{_esc(safety_line())}</code>")
    lines += [
        f"{th['tree_mid']} 📨 <b>Traffic</b> : <code>{SAFETY.get('sends', 0)}</code> sends {th['dot']} <code>{SAFETY.get('edits', 0)}</code> edits",
        f"{th['tree_mid']} 🚨 <b>Floods</b>  : <code>{SAFETY.get('floods', 0)}</code> {th['dot']} saved <code>{SAFETY.get('blocked_waits', 0):.0f}s</code>",
    ]
    try:
        import psutil
        vm = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=None)
        lines.append(
            f"{th['tree_mid']} 🖥 <b>System</b>  : CPU <code>{cpu:.1f}%</code> {th['dot']} RAM <code>{_fmt_bytes(vm.used)}/{_fmt_bytes(vm.total)}</code>"
        )
    except Exception:
        pass
    lines.append(f"{th['tree_end']} 🐍 <b>Python</b>  : <code>{platform.python_version()}</code>")

    bot_u = _MENU_BOT_META.get("username") or c.get("bot_username") or "n/a"
    lines.append(f"<i>{th['bullet']} Bot: @{_esc(bot_u)} ({_esc(_MENU_BOT_META.get('source') or c.get('mode'))})</i>")

    rows = [
        [
            _btn("🔄 ʀᴇғʀᴇsʜ", _cb("s"), style=_color_style("refresh", c)),
            _btn(f"🧵 ᴛᴀsᴋs ({active_tasks})", _cb("t"), style=_color_style("tasks", c)),
        ],
        [
            _btn(th["home"], _cb("h"), style=_color_style("home", c)),
            _btn(th["close"], _cb("x"), style=_color_style("close", c)),
        ],
    ]
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip("\n".join(lines), limit), rows


def build_tasks_view(cfg: Optional[Dict[str, Any]] = None, *, is_photo: bool = False):
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    procs = dict(_state.stop_processes or {})
    head = f"<b>🧵  ACTIVE TASKS</b>  <i>({len(procs)})</i>" if is_photo else _header_block(th, "🧵 ACTIVE TASKS", f"{len(procs)} tracked")
    lines = [head]
    if not procs:
        lines.append(f"<i>{th['bullet']} All quiet. Zero background tasks running.</i>")
    else:
        for name, task in list(procs.items())[:12]:
            st = "✅ done" if task.done() else "🔄 running"
            lines.append(f"{th['bullet']} <code>{_esc(name)}</code> — {st}")
        if len(procs) > 12:
            lines.append(f"<i>…and {len(procs) - 12} more.</i>")
    lines.append(f"\n<i>{th['bullet']} Stop:</i> <code>.stop</code> <i>or</i> <code>.stop &lt;name&gt;</code>")
    rows = [
        [
            _btn("🔄 ʀᴇғʀᴇsʜ", _cb("t"), style=_color_style("refresh", c)),
            _btn("📊 sᴛᴀᴛs", _cb("s"), style=_color_style("stats", c)),
        ],
        [
            _btn(th["home"], _cb("h"), style=_color_style("home", c)),
            _btn(th["close"], _cb("x"), style=_color_style("close", c)),
        ],
    ]
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip("\n".join(lines), limit), rows


def build_wallpaper_view(cfg: Optional[Dict[str, Any]] = None, *, is_photo: bool = False):
    """Live Wallpaper Rotation Studio right inside .menu!"""
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    pool = list_wallpapers(c)
    total = len(pool)
    idx = (int(c.get("wall_idx") or 0) % total) if total else 0
    cur_entry = pool[idx] if total else None
    w_mode = c.get("wall_mode", "next")
    cap_mode = c.get("caption_mode", "clean")
    label = _esc(cur_entry["label"]) if cur_entry else "None"
    src = cur_entry.get("source", "—") if cur_entry else "—"

    head = f"<b>🖼  WALLPAPER STUDIO</b>  <code>#{idx + 1}/{total}</code>" if total else "<b>🖼  WALLPAPER STUDIO</b>"
    if not is_photo:
        head = _header_block(th, "🖼 WALLPAPER STUDIO", f"{total} wallpapers")
    text = (
        f"{head}\n"
        f"{th['tree_top']} 🌄 <b>Active</b>  : <code>{label}</code> ({src})\n"
        f"{th['tree_mid']} 🔁 <b>Rotate</b>  : <code>{w_mode.upper()}</code>\n"
        f"{th['tree_mid']} 📝 <b>Caption</b> : <code>{cap_mode.upper()}</code>\n"
        f"{th['tree_end']} ➕ <b>Add</b>     : <code>.menuwall add &lt;url|reply&gt;</code>"
    )

    is_locked = (w_mode == "fixed")
    rows = [
        [
            _btn("◀ ᴘʀᴇᴠ", _cb("wp"), style=_color_style("nav", c)),
            _btn("🎲 ʀᴀɴᴅᴏᴍ", _cb("wr"), style=_color_style("shuffle", c)),
            _btn("ɴᴇxᴛ ▶", _cb("wn"), style=_color_style("nav", c)),
        ],
        [
            _btn(f"🔁 ᴍᴏᴅᴇ: {_sc(w_mode)}", _cb("wm"), style=_color_style("mode", c)),
            _btn(f"📝 ᴄᴀᴘ: {_sc(cap_mode)}", _cb("wc"), style=_color_style("cap", c)),
        ],
        [
            _btn(
                "🔒 ʟᴏᴄᴋᴇᴅ" if is_locked else "🔓 ʟᴏᴄᴋ ᴛʜɪs",
                _cb("wl"),
                style="danger" if is_locked else "success",
            ),
            _btn("🎨 ᴛʜᴇᴍᴇ", _cb("th"), style=_color_style("theme", c)),
        ],
        [
            _btn(th["home"], _cb("h"), style=_color_style("home", c)),
            _btn(th["close"], _cb("x"), style=_color_style("close", c)),
        ],
    ]
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip(text, limit), rows


def build_theme_view(cfg: Optional[Dict[str, Any]] = None, *, is_photo: bool = False):
    """Live Theme + Color Palette + Grid Studio!"""
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    cur_t = c["theme"]
    cur_cm = c.get("color_mode", "vivid")

    head = f"<b>🎨  THEME STUDIO</b>  <i>{cur_t.upper()} · {cur_cm.upper()}</i>"
    if not is_photo:
        head = _header_block(th, "🎨 THEME STUDIO", "Live Customizer")
    text = (
        f"{head}\n"
        f"{th['tree_top']} 🎨 <b>Style</b>  : <code>{cur_t.upper()}</code>\n"
        f"{th['tree_mid']} 🌈 <b>Colors</b> : <code>{cur_cm.upper()}</code>\n"
        f"{th['tree_mid']} 🗂 <b>Grid</b>   : <code>{c['rows']} × {c['cols']}</code> per page\n"
        f"{th['tree_end']} 🔢 <b>Counts</b> : <code>{'ON ✅' if c['show_counts'] else 'OFF ❌'}</code>"
    )

    def _m(active: bool, lbl: str) -> str:
        return f"● {lbl}" if active else lbl

    rows = [
        [
            _btn(_m(cur_t == "royal", "👑 ʀᴏʏᴀʟ"), _cb("ts:royal"), style="success" if cur_t == "royal" else "primary"),
            _btn(_m(cur_t == "cyber", "⚡ ᴄʏʙᴇʀ"), _cb("ts:cyber"), style="success" if cur_t == "cyber" else "primary"),
            _btn(_m(cur_t == "compact", "📱 ᴄᴏᴍᴘᴀᴄᴛ"), _cb("ts:compact"), style="success" if cur_t == "compact" else "primary"),
        ],
        [
            _btn(_m(cur_cm == "vivid", "🌈 ᴠɪᴠɪᴅ"), _cb("cm:vivid"), style="success" if cur_cm == "vivid" else "primary"),
            _btn(_m(cur_cm == "crimson", "🩸 ᴄʀɪᴍsᴏɴ"), _cb("cm:crimson"), style="success" if cur_cm == "crimson" else "danger"),
        ],
        [
            _btn(_m(cur_cm == "neon", "💠 ɴᴇᴏɴ"), _cb("cm:neon"), style="success" if cur_cm == "neon" else "primary"),
            _btn(_m(cur_cm == "classic", "🖤 ᴄʟᴀssɪᴄ"), _cb("cm:classic"), style="success" if cur_cm == "classic" else "primary"),
        ],
        [
            _btn(_m((c["rows"], c["cols"]) == (4, 2), "4×2"), _cb("tl:4:2"), style="success" if (c["rows"], c["cols"]) == (4, 2) else "primary"),
            _btn(_m((c["rows"], c["cols"]) == (5, 2), "5×2"), _cb("tl:5:2"), style="success" if (c["rows"], c["cols"]) == (5, 2) else "primary"),
            _btn(_m((c["rows"], c["cols"]) == (5, 3), "5×3"), _cb("tl:5:3"), style="success" if (c["rows"], c["cols"]) == (5, 3) else "primary"),
        ],
        [
            _btn(f"🔢 ᴄᴏᴜɴᴛs: {'ᴏɴ' if c['show_counts'] else 'ᴏғғ'}", _cb("tc"), style="success" if c["show_counts"] else "danger"),
            _btn("🖼 ᴡᴀʟʟs", _cb("w"), style=_color_style("wall", c)),
            _btn("🥷 ʜɪᴅᴇ", _cb("p"), style=_color_style("lock", c)),
        ],
        [
            _btn(th["home"], _cb("h"), style=_color_style("home", c)),
            _btn(th["close"], _cb("x"), style=_color_style("close", c)),
        ],
    ]
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip(text, limit), rows


def build_privacy_view(cfg: Optional[Dict[str, Any]] = None, *, is_photo: bool = False):
    """Live Branding, Stealth & Hide Studio — toggle EVERY element ON/OFF in 1 tap!"""
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    b_name = brand_name(c) or "(hidden)"
    b_ver = brand_version(c) or "(hidden)"
    head = "<b>🥷  PRIVACY &amp; BRAND STUDIO</b>"
    if not is_photo:
        head = _header_block(th, "🥷 PRIVACY & BRAND", "Hide / Rename Studio")
    text = (
        f"{head}\n"
        f"{th['tree_top']} 🏷 <b>Name</b>    : <code>{_esc(b_name)}</code>\n"
        f"{th['tree_mid']} 🔖 <b>Version</b> : <code>{_esc(b_ver)}</code>\n"
        f"{th['tree_end']} ✏️ <b>Rename</b>  : <code>.menuname &lt;text|hide&gt;</code>"
    )

    toggle_btns = []
    for sk, ck, lbl in PRIVACY_FIELDS:
        is_on = bool(c.get(ck, True))
        btn_lbl = f"{'✅' if is_on else '🙈'} {_sc(lbl)}"
        toggle_btns.append(_btn(btn_lbl, _cb(f"pv:{sk}"), style="success" if is_on else "danger"))
    rows = _chunk(toggle_btns, 2)
    rows.append([
        _btn("⚡ ɴᴏʀᴍᴀʟ", _cb("pr:normal"), style="primary"),
        _btn("✨ ᴍɪɴɪᴍᴀʟ", _cb("pr:minimal"), style="success"),
        _btn("🥷 sᴛᴇᴀʟᴛʜ", _cb("pr:stealth"), style="danger"),
    ])
    rows.append([
        _btn(th["home"], _cb("h"), style=_color_style("home", c)),
        _btn(th["close"], _cb("x"), style=_color_style("close", c)),
    ])
    limit = PHOTO_CAPTION_LIMIT if is_photo else TEXT_MESSAGE_LIMIT
    return _clip(text, limit), rows


def build_closed_view(cfg: Optional[Dict[str, Any]] = None):
    c = cfg if cfg is not None else menu_cfg_load()
    th = _theme(c)
    b_name = brand_name(c)
    if b_name:
        head = f"<b>{th['badge']}  {_esc(b_name)}  {th['badge']}</b>"
    else:
        head = f"<b>{th['badge']}  Menu Closed  {th['badge']}</b>"
    text = (
        f"{head}\n"
        f"<i>Tap below to open anytime.</i>"
    )
    rows = [[_btn(th["reopen"], _cb("h"), style=_color_style("reopen", c))]]
    return text, rows


async def build_search_results(event, query: str) -> List[Any]:
    builder = event.builder
    c = menu_cfg_load()
    th = _theme(c)
    q = query.strip().lower().lstrip(".")
    results: List[Any] = []
    if not q:
        text, btns = build_home_view(c, is_photo=False)
        results.append(
            await builder.article(
                title=f"👑 {_title(c)} — Type a command to search",
                description="Example: s spam · s admin · s clone · s music",
                text=text, buttons=btns, parse_mode="html", link_preview=False,
            )
        )
        return results

    for mname, meta in _ordered_modules():
        if len(results) >= 12:
            break
        desc = str((meta or {}).get("description") or mname)
        if q in mname.lower() or q in desc.lower():
            idx = _module_index(mname)
            text, btns = build_module_view(idx, 0, "all", 0, c, is_photo=False)
            results.append(
                await builder.article(
                    title=f"{_module_icon(mname)} Module: {mname} ({len((meta or {}).get('commands', []))})",
                    description=desc[:80],
                    text=text, buttons=btns, parse_mode="html", link_preview=False,
                )
            )

    for mname, meta in _ordered_modules():
        for cmd, htxt in (meta or {}).get("commands", []):
            if len(results) >= 25:
                break
            if q in str(cmd).lower() or q in str(htxt).lower():
                idx = _module_index(mname)
                card = (
                    f"{_header_block(th, f'{_module_icon(mname)} {cmd}', f'in {mname}')}\n"
                    f"{th['bullet']} {_esc(htxt)}\n\n"
                    f"<i>Tap below to browse the full <b>{_esc(mname)}</b> module.</i>"
                )
                results.append(
                    await builder.article(
                        title=f"{_module_icon(mname)} {cmd}",
                        description=f"[{mname}] {htxt}"[:90],
                        text=card,
                        buttons=[[
                            _btn(f"📂 ᴏᴘᴇɴ {_sc(mname[:12])}", _cb(f"m:{idx}:0:all:0"), style="primary"),
                            _btn(th["home"], _cb("h"), style="success"),
                        ]],
                        parse_mode="html", link_preview=False,
                    )
                )

    if not results:
        results.append(
            await builder.article(
                title=f"No match for '{query}'",
                description="Tap to open the full menu",
                text=(
                    f"<b>🔍 No match for</b> <code>{_esc(query)}</code>\n"
                    f"<i>Tap below to explore all {len(_state.command_registry or {})} modules.</i>"
                ),
                buttons=[[_btn(th["home"], _cb("h"), style="primary")]],
                parse_mode="html", link_preview=False,
            )
        )
    return results


# ── Inline / Callback Handlers ────────────────────────────────────────────
def _attach_bot_handlers(bot_client) -> None:
    if getattr(bot_client, "_sukuna_menu_hooked_v2", False):
        return
    bot_client._sukuna_menu_hooked_v2 = True
    bot_client._sukuna_menu_hooked = True

    @bot_client.on(events.InlineQuery())
    async def _menu_inline_query(event):
        uid = getattr(event.query, "user_id", None) or getattr(event, "sender_id", None)
        if not _is_allowed_user(uid):
            res = await event.builder.article(
                title="🔒 Private Domain",
                description="Only the owner can use this assistant bot.",
                text="<b>⛔ Access Denied.</b> This inline menu belongs to its owner.",
                parse_mode="html",
            )
            return await event.answer([res], cache_time=1, private=True)

        raw = (event.text or "").strip()
        low = raw.lower()
        cfg = menu_cfg_load()

        if low == "s" or low.startswith("s ") or low == "search" or low.startswith("search "):
            q = raw.split(" ", 1)[1] if " " in raw else ""
            results = await build_search_results(event, q)
            return await event.answer(results, cache_time=0, private=True)

        # Select & rotate wallpaper!
        no_pic = ("nopic" in low)
        do_advance = (not no_pic) and ("cur" not in low)
        wall_entry, w_idx, w_total = select_wallpaper(cfg, advance=do_advance, no_pic=no_pic)
        is_photo = wall_entry is not None
        text, buttons = build_home_view(cfg, is_photo=is_photo)
        b_name = brand_name(cfg) or "Menu"
        b_icon = brand_icon(cfg, "👑")
        title = f"{b_icon + ' ' if b_icon else ''}{b_name} — Interactive Menu"
        desc_parts = []
        if cfg.get("show_mods", True):
            desc_parts.append(f"{len(_state.command_registry or {})} plugins")
        if cfg.get("show_cmds", True):
            desc_parts.append(f"{_total_commands()} cmds")
        if w_total and cfg.get("show_wall_idx", True):
            desc_parts.append(f"Wall #{w_idx + 1}/{w_total}")
        desc = " · ".join(desc_parts) if desc_parts else "Tap to open"

        res_list = []
        if wall_entry is not None:
            try:
                target = _wall_file_or_url(wall_entry)
                if target and target.split("?", 1)[0].lower().endswith(".gif"):
                    res_list.append(
                        await event.builder.document(
                            file=target, title=title, description=desc,
                            type="gif", mime_type="image/gif",
                            text=text, buttons=buttons, parse_mode="html", link_preview=False,
                        )
                    )
                else:
                    media = await _get_photo_media(bot_client, wall_entry)
                    res_list.append(
                        await event.builder.photo(
                            file=media, text=text, buttons=buttons,
                            parse_mode="html", link_preview=False,
                        )
                    )
            except Exception as e:
                log.warning("[inline_menu] wallpaper build failed (%s) — using article", e)
                is_photo = False
                text, buttons = build_home_view(cfg, is_photo=False)

        if not res_list:
            res_list.append(
                await event.builder.article(
                    title=title, description=desc,
                    text=text, buttons=buttons, parse_mode="html", link_preview=False,
                )
            )

        if not low:
            st_text, st_btns = build_stats_view(cfg, is_photo=False)
            res_list.append(
                await event.builder.article(
                    title="📊 Live System Dashboard",
                    description="Uptime, shield status, tasks & traffic",
                    text=st_text, buttons=st_btns, parse_mode="html", link_preview=False,
                )
            )
        await event.answer(res_list, cache_time=0, private=True)

    @bot_client.on(events.CallbackQuery())
    async def _menu_callback_query(event):
        try:
            data = (event.data or b"").decode("utf-8", "ignore")
        except Exception:
            return
        if not data.startswith(CB_PREFIX):
            return
        if not _is_allowed_user(event.sender_id):
            return await event.answer("⛔ Only the Domain Owner can control this menu.", alert=True)

        action = data[len(CB_PREFIX) :]
        cfg = menu_cfg_load()
        pool = list_wallpapers(cfg)
        is_photo = (cfg.get("wall_mode") != "off" and len(pool) > 0)

        async def _safe_edit(text: str, buttons, toast: str = "", file_entry: Optional[Dict[str, Any]] = None):
            if toast:
                try:
                    await event.answer(toast)
                except Exception:
                    pass
            try:
                if file_entry is not None:
                    media = await _get_photo_media(bot_client, file_entry)
                    await event.edit(text, file=media, buttons=buttons, parse_mode="html", link_preview=False)
                else:
                    await event.edit(text, buttons=buttons, parse_mode="html", link_preview=False)
            except MessageNotModifiedError:
                try:
                    await event.answer("Already up to date ✓")
                except Exception:
                    pass
            except Exception as e:
                if file_entry is not None:
                    # Fallback if Telegram disallows media swap on this inline msg
                    try:
                        await event.edit(text, buttons=buttons, parse_mode="html", link_preview=False)
                        if not toast:
                            await event.answer("Wallpaper saved — run .menu to view!")
                        return
                    except Exception:
                        pass
                if "CAPTION" in str(e).upper() or "MEDIA" in str(e).upper():
                    try:
                        await event.edit(_clip(text, 850), buttons=buttons, parse_mode="html", link_preview=False)
                        return
                    except Exception:
                        pass
                log.debug("[inline_menu] callback edit failed: %s", e)

        if action == "n":
            return await event.answer("✦ Sukuna-X Domain Menu")

        if action == "i":
            b_name = brand_name(cfg) or "Private Menu"
            b_ver = brand_version(cfg)
            hdr = f"{brand_icon(cfg, '👑') + ' ' if brand_icon(cfg, '👑') else ''}{b_name}" + (f" {b_ver}" if b_ver else "")
            info = (
                f"{hdr}\n"
                f"🧩 Plugins: {len(_state.command_registry or {})}  •  Cmds: {_total_commands()}\n"
                f"🎨 Style: {cfg['theme']} · Colors: {cfg['color_mode']}\n"
                f"🖼 Walls: {len(pool)} · Mode: {cfg['wall_mode']} · Cap: {cfg['caption_mode']}\n\n"
                "Commands:\n"
                ".menuname <text|hide>\n"
                ".menuhide ver|name|all|none\n"
                ".menupreset normal|minimal|stealth\n"
                ".menuwall add <url|reply>"
            )
            return await event.answer(info, alert=True)

        # ── Privacy / Branding / Hide Studio live actions ──
        if action == "p":
            t, b = build_privacy_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b)
        if action.startswith("pv:"):
            sk = action.split(":", 1)[1]
            ck = resolve_privacy_key(sk)
            if ck:
                cfg[ck] = not bool(cfg.get(ck, True))
                menu_cfg_save(cfg)
                lbl = sk.upper()
                toast = f"{lbl} → {'VISIBLE ✅' if cfg[ck] else 'HIDDEN 🙈'}"
            else:
                toast = "Unknown toggle"
            t, b = build_privacy_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=toast)
        if action.startswith("pr:"):
            preset = action.split(":", 1)[1]
            ok, cfg = apply_brand_preset(preset, cfg)
            if ok:
                t, b = build_home_view(cfg, is_photo=is_photo)
                return await _safe_edit(t, b, toast=f"Preset → {preset.upper()} ✨")
            t, b = build_privacy_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast="Unknown preset")

        if action == "h":
            t, b = build_home_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b)
        if action == "x":
            t, b = build_closed_view(cfg)
            return await _safe_edit(t, b, toast="Menu closed")
        if action == "s":
            t, b = build_stats_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast="Refreshed ⚡")
        if action == "t":
            t, b = build_tasks_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b)

        # ── Wallpaper Studio live actions ──
        if action == "w":
            t, b = build_wallpaper_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b)
        if action in ("wn", "wp", "wr"):
            step = 1 if action == "wn" else (-1 if action == "wp" else 0)
            entry, w_idx, w_total = select_wallpaper(cfg, step=step, shuffle=(action == "wr"))
            cfg = menu_cfg_load()
            t, b = build_wallpaper_view(cfg, is_photo=bool(entry))
            toast = f"🖼 #{w_idx + 1}/{w_total}: {entry['label']}" if entry else "No wallpapers"
            return await _safe_edit(t, b, toast=toast, file_entry=entry)
        if action == "wm":
            cur = cfg.get("wall_mode", "next")
            nxt = WALL_MODES[(WALL_MODES.index(cur) + 1) % len(WALL_MODES)]
            cfg["wall_mode"] = nxt
            if nxt == "fixed" and pool:
                cfg["wall_fixed"] = int(cfg.get("wall_idx") or 0) % len(pool)
            menu_cfg_save(cfg)
            t, b = build_wallpaper_view(cfg, is_photo=(nxt != "off" and bool(pool)))
            return await _safe_edit(t, b, toast=f"Rotate → {nxt.upper()}")
        if action == "wc":
            cur = cfg.get("caption_mode", "clean")
            nxt = CAPTION_MODES[(CAPTION_MODES.index(cur) + 1) % len(CAPTION_MODES)]
            cfg["caption_mode"] = nxt
            menu_cfg_save(cfg)
            t, b = build_wallpaper_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=f"Caption → {nxt.upper()}")
        if action == "wl":
            if not pool:
                return await event.answer("No wallpapers to lock!", alert=True)
            if cfg.get("wall_mode") == "fixed":
                cfg["wall_mode"] = "next"
                toast = "Unlocked → NEXT rotation"
            else:
                cfg["wall_mode"] = "fixed"
                cfg["wall_fixed"] = int(cfg.get("wall_idx") or 0) % len(pool)
                toast = f"Locked on #{cfg['wall_fixed'] + 1} 🔒"
            menu_cfg_save(cfg)
            t, b = build_wallpaper_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=toast)

        # ── Theme & Color Studio live actions ──
        if action == "th":
            t, b = build_theme_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b)
        if action.startswith("ts:"):
            nt = action.split(":", 1)[1]
            if nt in THEMES:
                cfg["theme"] = nt
                menu_cfg_save(cfg)
            t, b = build_theme_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=f"Style → {nt.upper()} ✨")
        if action.startswith("cm:"):
            nc = action.split(":", 1)[1]
            if nc in COLOR_MODES:
                cfg["color_mode"] = nc
                menu_cfg_save(cfg)
            t, b = build_theme_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=f"Colors → {nc.upper()} 🌈")
        if action.startswith("tl:"):
            parts = action.split(":")
            if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
                cfg["rows"] = max(2, min(8, int(parts[1])))
                cfg["cols"] = max(1, min(3, int(parts[2])))
                menu_cfg_save(cfg)
            t, b = build_theme_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=f"Grid → {cfg['rows']}×{cfg['cols']}")
        if action == "tc":
            cfg["show_counts"] = not bool(cfg.get("show_counts", True))
            menu_cfg_save(cfg)
            t, b = build_theme_view(cfg, is_photo=is_photo)
            return await _safe_edit(t, b, toast=f"Counts → {'ON' if cfg['show_counts'] else 'OFF'}")

        if action.startswith("a:"):
            page = int(action.split(":", 1)[1]) if action.split(":", 1)[1].isdigit() else 0
            t, b = build_all_modules_view(page, cfg, is_photo=is_photo)
            return await _safe_edit(t, b)
        if action.startswith("c:"):
            parts = action.split(":")
            if len(parts) == 3:
                page = int(parts[2]) if parts[2].isdigit() else 0
                t, b = build_category_view(parts[1], page, cfg, is_photo=is_photo)
                return await _safe_edit(t, b)
        if action.startswith("m:"):
            parts = action.split(":")
            if len(parts) == 5:
                try:
                    t, b = build_module_view(int(parts[1]), int(parts[2]), parts[3], int(parts[4]), cfg, is_photo=is_photo)
                except ValueError:
                    return
                return await _safe_edit(t, b)

    log.info("[inline_menu] v2.0 interactive handlers attached (wallpapers + vivid colors)")


# ── BotFather Automation ──────────────────────────────────────────────────
async def _bf_send_and_clean(conv, user_client, text: str):
    try:
        m = await conv.send_message(text)
    except YouBlockedUserError:
        await user_client(UnblockRequest("@BotFather"))
        m = await conv.send_message(text)
    r = await conv.get_response()
    return m, r


async def bf_enable_inline(
    user_client, bot_username: str, placeholder: str = "Search Sukuna-X commands…",
) -> Tuple[bool, str]:
    uname = bot_username.lstrip("@").strip()
    if not uname:
        return False, "Missing bot username"
    handle = f"@{uname}"
    to_delete = []
    try:
        async with user_client.conversation("@BotFather", timeout=25) as conv:
            for msg in ["/setinline", handle, placeholder]:
                m, r = await _bf_send_and_clean(conv, user_client, msg)
                to_delete.extend([m.id, r.id])
                rtxt = (getattr(r, "raw_text", "") or "").lower()
                if "invalid" in rtxt or "sorry" in rtxt or "can't" in rtxt:
                    return False, (getattr(r, "raw_text", "") or "BotFather rejected")[:120]
            try:
                for msg in ["/setinlinefeedback", handle, "Enabled"]:
                    m, r = await _bf_send_and_clean(conv, user_client, msg)
                    to_delete.extend([m.id, r.id])
            except Exception:
                pass
        try:
            await user_client.delete_messages("@BotFather", to_delete)
        except Exception:
            pass
        return True, "Inline mode enabled via @BotFather"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"[:140]


async def bf_create_assistant_bot(user_client) -> Tuple[Optional[str], Optional[str], str]:
    token_rx = re.compile(r"\b(\d{6,14}:[A-Za-z0-9_-]{30,50})\b")
    to_delete = []
    try:
        async with user_client.conversation("@BotFather", timeout=30) as conv:
            m, r = await _bf_send_and_clean(conv, user_client, "/newbot")
            to_delete.extend([m.id, r.id])
            if any(k in (getattr(r, "raw_text", "") or "").lower() for k in ("too many", "limit")):
                return None, None, "BotFather limit reached. Use `.menubot use 1` or `.menubot <token>`."
            m, r = await _bf_send_and_clean(conv, user_client, "Sukuna-X Menu")
            to_delete.extend([m.id, r.id])
            token = username = None
            for _ in range(4):
                suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
                cand = f"sukuna_menu_{suffix}_bot"
                m, r = await _bf_send_and_clean(conv, user_client, cand)
                to_delete.extend([m.id, r.id])
                mt = token_rx.search(getattr(r, "raw_text", "") or "")
                if mt:
                    token, username = mt.group(1), cand
                    break
            try:
                await user_client.delete_messages("@BotFather", to_delete)
            except Exception:
                pass
            if not token:
                return None, None, "Could not claim a bot username from @BotFather."
        await bf_enable_inline(user_client, username)
        return token, username, ""
    except Exception as e:
        return None, None, f"{type(e).__name__}: {e}"[:150]


# ── Assistant Bot Lifecycle Manager ───────────────────────────────────────
def _get_lock() -> asyncio.Lock:
    global _MENU_BOT_LOCK
    if _MENU_BOT_LOCK is None:
        _MENU_BOT_LOCK = asyncio.Lock()
    return _MENU_BOT_LOCK


def _api_creds(main_client) -> Tuple[int, str]:
    api_id = int(_state.ACTIVE_API_ID or getattr(main_client, "api_id", 0) or 0)
    api_hash = str(_state.ACTIVE_API_HASH or getattr(main_client, "api_hash", "") or "")
    if not api_id or not api_hash:
        try:
            from .config import API_ID, API_HASH
            api_id = api_id or int(API_ID or 0)
            api_hash = api_hash or str(API_HASH or "")
        except Exception:
            pass
    return api_id, api_hash


async def _connect_dedicated_token(main_client, token: str, session_path: str = MENU_SESSION_PATH):
    api_id, api_hash = _api_creds(main_client)
    if not api_id or not api_hash:
        return None, None, "API_ID/API_HASH missing"
    os.makedirs(DATA_DIR, exist_ok=True)
    bc = TelegramClient(session_path, api_id, api_hash)
    try:
        await bc.start(bot_token=token)
        me = await asyncio.wait_for(bc.get_me(), timeout=25)
    except Exception as e:
        try:
            await bc.disconnect()
        except Exception:
            pass
        return None, None, f"{type(e).__name__}: {e}"[:140]
    _attach_bot_handlers(bc)
    return bc, me, ""


async def _disconnect_dedicated_bot() -> None:
    global _MENU_BOT_CLIENT
    if _MENU_BOT_CLIENT is not None and _MENU_BOT_META.get("is_dedicated"):
        try:
            await _MENU_BOT_CLIENT.disconnect()
        except Exception:
            pass
    _MENU_BOT_CLIENT = None
    _MENU_BOT_META.update(username="", id=0, source="", bc_slot=0, is_dedicated=False)


async def _try_botcontroller_slot(main_client, slot: int):
    try:
        from plugins import botcontroller as bc_mod
        bc = await bc_mod._bot_client(main_client, slot)
        if bc is None:
            return None, None
        me = await asyncio.wait_for(bc.get_me(), timeout=20)
        _attach_bot_handlers(bc)
        return bc, me
    except Exception as e:
        log.debug("[inline_menu] botcontroller slot %s unavailable: %s", slot, e)
        return None, None


async def get_or_start_menu_bot(main_client) -> Tuple[Optional[TelegramClient], str]:
    global _MENU_BOT_CLIENT
    async with _get_lock():
        if _MENU_BOT_CLIENT is not None and _MENU_BOT_CLIENT.is_connected() and _MENU_BOT_META.get("username"):
            return _MENU_BOT_CLIENT, _MENU_BOT_META["username"]
        cfg = menu_cfg_load()
        mode = cfg.get("mode", "auto")

        if mode == "dedicated" and cfg.get("token"):
            bc, me, err = await _connect_dedicated_token(main_client, cfg["token"])
            if bc and me and me.username:
                _MENU_BOT_CLIENT = bc
                _MENU_BOT_META.update(username=me.username, id=me.id, source="dedicated", bc_slot=0, is_dedicated=True)
                return bc, me.username
            log.warning("[inline_menu] dedicated bot failed: %s", err)

        if mode == "bc_slot" and int(cfg.get("bc_slot") or 0) > 0:
            slot = int(cfg["bc_slot"])
            bc, me = await _try_botcontroller_slot(main_client, slot)
            if bc and me and me.username:
                _MENU_BOT_CLIENT = bc
                _MENU_BOT_META.update(username=me.username, id=me.id, source="bc_slot", bc_slot=slot, is_dedicated=False)
                return bc, me.username

        env_tok = os.environ.get("ASSISTANT_BOT_TOKEN", "").strip()
        if env_tok and ":" in env_tok:
            bc, me, err = await _connect_dedicated_token(main_client, env_tok)
            if bc and me and me.username:
                _MENU_BOT_CLIENT = bc
                _MENU_BOT_META.update(username=me.username, id=me.id, source="env", bc_slot=0, is_dedicated=True)
                return bc, me.username

        bc_data = load_store(BC_STORE)
        bots = bc_data.get("bots") if isinstance(bc_data, dict) else []
        for idx, rec in enumerate(bots or [], start=1):
            if rec.get("frozen"):
                continue
            bc, me = await _try_botcontroller_slot(main_client, idx)
            if bc and me and me.username:
                _MENU_BOT_CLIENT = bc
                _MENU_BOT_META.update(username=me.username, id=me.id, source="auto_bc", bc_slot=idx, is_dedicated=False)
                return bc, me.username
        return None, ""


def schedule_menu_bot_warmup(main_client) -> None:
    if not hasattr(main_client, "is_connected") or not hasattr(main_client, "inline_query"):
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return

    async def _warm():
        await asyncio.sleep(3)
        try:
            await _refresh_owner_cache(main_client)
            bc, uname = await get_or_start_menu_bot(main_client)
            if bc and uname:
                log.info("[inline_menu] ⚡ pre-warmed @%s", uname)
                # Pre-upload local wallpapers so first .menu opens instantly (<0.2s)
                cfg = menu_cfg_load()
                if cfg.get("wall_mode") != "off":
                    for wp in list_wallpapers(cfg)[:6]:
                        if wp.get("type") == "file":
                            try:
                                await _get_photo_media(bc, wp)
                            except Exception:
                                pass
                    log.info("[inline_menu] 🖼 cached %d wallpaper(s)", len(_PHOTO_CACHE))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.debug("[inline_menu] warmup skipped: %s", e)

    _state.BG_TASKS.append(loop.create_task(_warm()))


# ── Public Entry: Open Inline `.menu` ─────────────────────────────────────
async def open_inline_menu(client, event, query: str = "menu") -> bool:
    global _LAST_PING_MS
    cfg = menu_cfg_load()
    await _refresh_owner_cache(client)

    if not hasattr(client, "inline_query"):
        await event.edit(build_home_text_fallback(cfg, "Inline bot unavailable in this session"), link_preview=False)
        return False

    t0 = time.time()
    bc, bot_username = await get_or_start_menu_bot(client)
    if not bc or not bot_username:
        await event.edit(
            build_home_text_fallback(cfg, "No assistant bot connected yet — run `.menubot auto` or `.menubot <token>`"),
            link_preview=False,
        )
        return False

    async def _call_and_click(q: str) -> None:
        results = await client.inline_query(bot_username, q)
        if not results:
            raise RuntimeError("Assistant bot returned empty inline results")
        await results[0].click(event.chat_id, reply_to=getattr(event, "reply_to_msg_id", None), hide_via=True)

    try:
        await _call_and_click(query)
        _LAST_PING_MS = int((time.time() - t0) * 1000)
        try:
            await event.delete()
        except Exception:
            pass
        return True
    except BotInlineDisabledError:
        if cfg.get("auto_setinline", True):
            try:
                await event.edit(f"⚙️ Enabling inline mode on @{bot_username} via @BotFather…")
                ok, _why = await bf_enable_inline(client, bot_username)
                if ok:
                    await _call_and_click(query)
                    _LAST_PING_MS = int((time.time() - t0) * 1000)
                    try:
                        await event.delete()
                    except Exception:
                        pass
                    return True
            except Exception as retry_err:
                log.debug("[inline_menu] retry after /setinline failed: %s", retry_err)
        await event.edit(
            build_home_text_fallback(cfg, f"Inline mode OFF for @{bot_username} — run `.menuauto`"),
            link_preview=False,
        )
        return False
    except ChatSendInlineForbiddenError:
        await event.edit(build_home_text_fallback(cfg, "Inline bots are restricted in this group"), link_preview=False)
        return False
    except (BotResponseTimeoutError, BotMethodInvalidError) as e:
        await event.edit(build_home_text_fallback(cfg, f"Inline unavailable ({type(e).__name__})"), link_preview=False)
        return False
    except Exception as e:
        if cfg.get("wall_mode") != "off" and query == "menu":
            try:
                await _call_and_click("menu:nopic")
                _LAST_PING_MS = int((time.time() - t0) * 1000)
                try:
                    await event.delete()
                except Exception:
                    pass
                return True
            except Exception:
                pass
        log.warning("[inline_menu] open failed: %r", e, exc_info=True)
        err_note = f"Inline error: {type(e).__name__}: {str(e)[:80]}" if str(e) else f"Inline error: {type(e).__name__}"
        await event.edit(build_home_text_fallback(cfg, err_note), link_preview=False)
        return False


# ── Command Registration ──────────────────────────────────────────────────
def register_menu_commands(client) -> None:
    """Register .menubot, .menuauto, .menuwall, .menupic, .menucolor, .menucap, .menulayout, .menustyle, .menutitle."""

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuwall(?:\s+([\s\S]+))?$"))
    async def _menuwall_cmd(event):
        raw = (event.pattern_match.group(1) or "").strip()
        parts = raw.split(None, 2) if raw else []
        sub = parts[0].lower() if parts else "list"
        cfg = menu_cfg_load()
        pool = list_wallpapers(cfg)

        # List / status
        if sub in ("list", "status", "ls"):
            th = _theme(cfg)
            lines = [
                f"{th['top']}",
                f"   🖼  **MENU WALLPAPERS** (`{len(pool)}` active)",
                f"{th['bot']}",
                f"{th['tree_top']} **Rotate Mode** : `{cfg['wall_mode'].upper()}`",
                f"{th['tree_mid']} **Caption Mode**: `{cfg['caption_mode'].upper()}`",
                f"{th['tree_end']} **Color Mode**  : `{cfg['color_mode'].upper()}`",
                th["div"],
            ]
            if not pool:
                lines.append("• _(No wallpapers — `.menuwall reset` to restore defaults)_")
            cur = (int(cfg.get("wall_idx") or 0) % len(pool)) if pool else -1
            for i, e in enumerate(pool):
                mark = "▶️" if i == cur else "  "
                lock = " 🔒" if (cfg["wall_mode"] == "fixed" and i == (cfg.get("wall_fixed", 0) % len(pool))) else ""
                lines.append(f"{mark} **`#{i + 1}`** `{e['label']}` ({e['source']}){lock}")
            lines += [
                th["div"],
                "• `.menuwall add <url|pin.it>` or **reply to photo**",
                "• `.menuwall del <n>` · `.menuwall set <n>` · `.menuwall preview <n>`",
                "• `.menuwall mode next|random|fixed|off`",
                "• `.menuwall caption clean|title|full`",
                "• `.menuwall rotate <n> [90|180|270]` · `.menuwall reset`",
            ]
            return await event.edit("\n".join(lines), link_preview=False)

        # Add wallpaper (reply photo OR URL / Pinterest link)
        if sub == "add":
            arg_url = raw[len("add"):].strip()
            label = ""
            if arg_url and " " in arg_url and arg_url.startswith("http"):
                arg_url, label = arg_url.split(None, 1)
            if not arg_url:
                reply = await event.get_reply_message()
                if not reply or not getattr(reply, "media", None):
                    return await event.edit(
                        "⚠️ Reply to a **photo** with `.menuwall add` OR use `.menuwall add <https-url|pin.it>`.",
                        link_preview=False,
                    )
                await event.edit("📥 Saving replied photo as menu wallpaper…")
                os.makedirs(CUSTOM_WALL_DIR, exist_ok=True)
                fname = f"wall_{int(time.time())}_{random.randint(100, 999)}.jpg"
                out_path = os.path.join(CUSTOM_WALL_DIR, fname)
                saved = await client.download_media(reply, file=out_path)
                if not saved or not os.path.isfile(saved):
                    return await event.edit("❌ Could not download replied image.", link_preview=False)
                # Normalize via Pillow if available
                try:
                    from PIL import Image, ImageOps
                    im = ImageOps.exif_transpose(Image.open(saved)).convert("RGB")
                    if max(im.size) > 1600:
                        im.thumbnail((1600, 1600))
                    im.save(out_path, "JPEG", quality=92, optimize=True)
                    if saved != out_path and os.path.exists(saved):
                        os.remove(saved)
                    saved = out_path
                except Exception:
                    pass
                lbl = label or f"TG Photo #{len(pool) + 1}"
                cfg["wall_custom"].append({"type": "file", "path": saved, "label": lbl})
                menu_cfg_save(cfg)
                return await event.edit(f"✅ **Added wallpaper `#{len(pool) + 1}`** (`{lbl}`)! Run `.menu` to enjoy.", link_preview=False)

            if not _is_valid_pic_url(arg_url):
                return await event.edit("❌ Pass a valid `https://` image or `pin.it` URL.", link_preview=False)
            await event.edit("📥 Fetching & saving wallpaper locally…")
            try:
                loop = asyncio.get_running_loop()
                out_path, lbl = await loop.run_in_executor(None, _download_and_save_wallpaper, arg_url, label)
            except Exception as e:
                return await event.edit(f"❌ **Failed to add wallpaper:** `{e}`", link_preview=False)
            cfg["wall_custom"].append({"type": "file", "path": out_path, "label": lbl})
            menu_cfg_save(cfg)
            return await event.edit(f"✅ **Wallpaper `#{len(pool) + 1}` saved** (`{lbl}`)! Run `.menu` to see it.", link_preview=False)

        # Delete wallpaper #n
        if sub in ("del", "rm", "remove") and len(parts) >= 2 and parts[1].isdigit():
            n = int(parts[1])
            if n < 1 or n > len(pool):
                return await event.edit(f"❌ Invalid slot `#{n}` (1–{len(pool)}).", link_preview=False)
            entry = pool[n - 1]
            if entry["source"] == "default":
                if entry["id"] not in cfg["wall_disabled_defaults"]:
                    cfg["wall_disabled_defaults"].append(entry["id"])
            elif entry["source"] == "legacy":
                cfg["pic"] = ""
            else:
                raw_e = entry.get("raw")
                cfg["wall_custom"] = [x for x in cfg["wall_custom"] if x != raw_e]
                fp = entry.get("path")
                if fp and fp.startswith(CUSTOM_WALL_DIR) and os.path.isfile(fp):
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
            _PHOTO_CACHE.clear()
            menu_cfg_save(cfg)
            return await event.edit(f"🗑 Deleted wallpaper `#{n}` (`{entry['label']}`).", link_preview=False)

        # Rotate wallpaper #n (fixes sideways Pinterest images in 1 command!)
        if sub == "rotate" and len(parts) >= 2 and parts[1].isdigit():
            n = int(parts[1])
            deg = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 90
            if n < 1 or n > len(pool):
                return await event.edit(f"❌ Invalid slot `#{n}` (1–{len(pool)}).", link_preview=False)
            entry = pool[n - 1]
            if entry.get("type") != "file":
                return await event.edit("❌ Only local saved wallpapers can be rotated.", link_preview=False)
            try:
                from PIL import Image, ImageOps
                im = ImageOps.exif_transpose(Image.open(entry["path"])).convert("RGB")
                if deg == 90:
                    im = im.transpose(Image.Transpose.ROTATE_90)
                elif deg == 180:
                    im = im.transpose(Image.Transpose.ROTATE_180)
                elif deg == 270:
                    im = im.transpose(Image.Transpose.ROTATE_270)
                else:
                    im = im.rotate(deg, expand=True)
                os.makedirs(CUSTOM_WALL_DIR, exist_ok=True)
                if entry["source"] == "default":
                    # Save rotated copy in custom so repo default stays untouched
                    out_p = os.path.join(CUSTOM_WALL_DIR, f"rot_{entry['id']}")
                    im.save(out_p, "JPEG", quality=94, optimize=True)
                    cfg["wall_disabled_defaults"].append(entry["id"])
                    cfg["wall_custom"].append({"type": "file", "path": out_p, "label": entry["label"]})
                    menu_cfg_save(cfg)
                else:
                    im.save(entry["path"], "JPEG", quality=94, optimize=True)
                _PHOTO_CACHE.clear()
                return await event.edit(f"🔄 Rotated wallpaper `#{n}` by `{deg}°`!", link_preview=False)
            except Exception as e:
                return await event.edit(f"❌ Rotate failed: `{e}`", link_preview=False)

        # Lock / set wallpaper #n
        if sub in ("set", "lock") and len(parts) >= 2 and parts[1].isdigit():
            n = int(parts[1])
            if n < 1 or n > len(pool):
                return await event.edit(f"❌ Invalid slot `#{n}` (1–{len(pool)}).", link_preview=False)
            cfg["wall_mode"] = "fixed"
            cfg["wall_fixed"] = n - 1
            cfg["wall_idx"] = n - 1
            menu_cfg_save(cfg)
            return await event.edit(f"🔒 Locked menu wallpaper to **`#{n}`** (`{pool[n - 1]['label']}`).", link_preview=False)

        # Mode
        if sub == "mode" and len(parts) >= 2 and parts[1].lower() in WALL_MODES:
            m = parts[1].lower()
            cfg["wall_mode"] = m
            menu_cfg_save(cfg)
            return await event.edit(f"✅ Wallpaper rotation mode → **`{m.upper()}`**", link_preview=False)

        # Caption density
        if sub in ("cap", "caption") and len(parts) >= 2 and parts[1].lower() in CAPTION_MODES:
            cm = parts[1].lower()
            cfg["caption_mode"] = cm
            menu_cfg_save(cfg)
            return await event.edit(f"✅ Caption mode → **`{cm.upper()}`** (`clean` · `title` · `full`)", link_preview=False)

        # Jump next / prev / shuffle
        if sub in ("next", "prev", "shuffle"):
            entry, w_idx, w_total = select_wallpaper(
                cfg,
                step=1 if sub == "next" else (-1 if sub == "prev" else 0),
                shuffle=(sub == "shuffle"),
            )
            if not entry:
                return await event.edit("❌ No active wallpapers.", link_preview=False)
            return await event.edit(f"🖼 Active wallpaper → **`#{w_idx + 1}/{w_total}`** (`{entry['label']}`)", link_preview=False)

        # Preview
        if sub == "preview":
            n = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else ((int(cfg.get("wall_idx") or 0) % len(pool)) + 1 if pool else 0)
            if n < 1 or n > len(pool):
                return await event.edit(f"❌ Invalid slot `#{n}`.", link_preview=False)
            entry = pool[n - 1]
            await client.send_file(event.chat_id, _wall_file_or_url(entry), caption=f"🖼 Wallpaper **#{n}/{len(pool)}** — `{entry['label']}` ({entry['source']})")
            return await event.delete()

        # Reset
        if sub in ("reset", "clear"):
            if len(parts) >= 2 and parts[1].lower() == "all":
                for e in list(cfg["wall_custom"]):
                    p = e.get("path")
                    if p and p.startswith(CUSTOM_WALL_DIR) and os.path.isfile(p):
                        try:
                            os.remove(p)
                        except OSError:
                            pass
                cfg["wall_custom"] = []
            cfg["wall_disabled_defaults"] = []
            cfg["pic"] = ""
            cfg["wall_mode"] = "next"
            cfg["wall_idx"] = 0
            cfg["wall_fixed"] = 0
            _PHOTO_CACHE.clear()
            menu_cfg_save(cfg)
            return await event.edit("♻️ **Default 4 wallpapers restored!** Rotation set to `NEXT`.", link_preview=False)

        await event.edit(
            "⚠️ Usage: `.menuwall` · `add <url|pin.it|reply>` · `del <n>` · `set <n>` · `rotate <n> [deg]` · `mode next|random|fixed|off` · `caption clean|title|full` · `preview <n>` · `reset [all]`",
            link_preview=False,
        )

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menucolor(?:\s+(\S+))?$"))
    async def _menucolor_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip().lower()
        cfg = menu_cfg_load()
        if not arg or arg not in COLOR_MODES:
            return await event.edit(
                f"🌈 **Current button color mode:** `{cfg['color_mode']}`\n"
                "Choose: `.menucolor vivid` · `.menucolor crimson` · `.menucolor neon` · `.menucolor classic`\n"
                "_(Also switchable live inside `.menu` → 🎨 Theme!)_",
                link_preview=False,
            )
        cfg["color_mode"] = arg
        menu_cfg_save(cfg)
        await event.edit(f"✅ **Button color mode → `{arg.upper()}`!** Run `.menu` to preview.", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menucap(?:\s+(\S+))?$"))
    async def _menucap_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip().lower()
        cfg = menu_cfg_load()
        if not arg or arg not in CAPTION_MODES:
            return await event.edit(
                f"📝 **Current caption mode:** `{cfg['caption_mode']}`\n"
                "Choose: `.menucap clean` · `.menucap title` · `.menucap full`",
                link_preview=False,
            )
        cfg["caption_mode"] = arg
        menu_cfg_save(cfg)
        await event.edit(f"✅ **Caption mode → `{arg.upper()}`!**", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menubot(?:\s+([\s\S]+))?$"))
    async def _menubot_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip()
        low = arg.lower()
        cfg = menu_cfg_load()
        if not arg or low == "status":
            bot_u = _MENU_BOT_META.get("username") or cfg.get("bot_username") or "not connected"
            src = _MENU_BOT_META.get("source") or cfg.get("mode") or "auto"
            th = _theme(cfg)
            return await event.edit(
                f"{th['top']}\n   🤖  **INLINE MENU BOT STATUS**\n{th['bot']}\n"
                f"{th['tree_top']} **Bot**    : `@{bot_u.lstrip('@') if bot_u != 'not connected' else bot_u}`\n"
                f"{th['tree_mid']} **Source** : `{src}`\n"
                f"{th['tree_mid']} **Style**  : `{cfg['theme']}` · Colors `{cfg['color_mode']}` · Grid `{cfg['rows']}×{cfg['cols']}`\n"
                f"{th['tree_mid']} **Walls**  : `{len(list_wallpapers(cfg))}` ({cfg['wall_mode']}) · Cap `{cfg['caption_mode']}`\n"
                f"{th['tree_end']} **Title**  : `{_title(cfg)}`\n{th['div']}\n"
                "• `.menubot auto` · `.menubot <token>` · `.menubot use <slot>` · `.menubot off`",
                link_preview=False,
            )
        if low in ("off", "reset", "clear"):
            await _disconnect_dedicated_bot()
            cfg.update(token="", bot_id=0, bot_username="", mode="auto", bc_slot=0)
            menu_cfg_save(cfg)
            return await event.edit("♻️ **Dedicated menu bot cleared.** Back to `auto` mode.", link_preview=False)
        if low == "auto":
            await event.edit("🤖 Creating assistant bot via **@BotFather** + enabling `/setinline`…")
            tok, uname, err = await bf_create_assistant_bot(client)
            if not tok:
                return await event.edit(f"❌ **Auto-create failed:** `{err}`", link_preview=False)
            await _disconnect_dedicated_bot()
            cfg.update(token=tok, bot_username=uname or "", mode="dedicated", bc_slot=0)
            menu_cfg_save(cfg)
            bc, me, cerr = await _connect_dedicated_token(client, tok)
            if not bc or not me:
                return await event.edit(f"⚠️ Created `@{uname}`, connect failed: `{cerr}`", link_preview=False)
            global _MENU_BOT_CLIENT
            _MENU_BOT_CLIENT = bc
            _MENU_BOT_META.update(username=me.username, id=me.id, source="dedicated", bc_slot=0, is_dedicated=True)
            cfg.update(bot_id=me.id, bot_username=me.username)
            menu_cfg_save(cfg)
            return await event.edit(f"✅ **Assistant Bot Ready!** `@{me.username}`\n⚡ Inline mode + feedback **ENABLED**\n🎉 Type `.menu`!", link_preview=False)
        m_use = re.match(r"^use\s+(\d+)$", low)
        if m_use:
            slot = int(m_use.group(1))
            bc, me = await _try_botcontroller_slot(client, slot)
            if not bc or not me or not me.username:
                return await event.edit(f"❌ BotController slot `{slot}` unavailable.", link_preview=False)
            await _disconnect_dedicated_bot()
            cfg.update(mode="bc_slot", bc_slot=slot, bot_id=me.id, bot_username=me.username, token="")
            menu_cfg_save(cfg)
            _MENU_BOT_CLIENT = bc
            _MENU_BOT_META.update(username=me.username, id=me.id, source="bc_slot", bc_slot=slot, is_dedicated=False)
            ok, why = await bf_enable_inline(client, me.username)
            return await event.edit(f"✅ Linked slot `{slot}` (`@{me.username}`)\n{'✅ Inline ON' if ok else f'⚠️ {why}'}", link_preview=False)
        if ":" in arg and re.match(r"^\d{6,14}:[A-Za-z0-9_-]{30,50}$", arg):
            await event.edit("🔄 Verifying bot token…")
            await _disconnect_dedicated_bot()
            bc, me, err = await _connect_dedicated_token(client, arg)
            if not bc or not me or not me.username:
                return await event.edit(f"❌ Invalid token: `{err}`", link_preview=False)
            cfg.update(token=arg, bot_id=me.id, bot_username=me.username, mode="dedicated", bc_slot=0)
            menu_cfg_save(cfg)
            _MENU_BOT_CLIENT = bc
            _MENU_BOT_META.update(username=me.username, id=me.id, source="dedicated", bc_slot=0, is_dedicated=True)
            ok, why = await bf_enable_inline(client, me.username)
            return await event.edit(f"✅ Connected `@{me.username}`\n{'✅ Inline ON' if ok else f'⚠️ {why}'}", link_preview=False)
        await event.edit("⚠️ Usage: `.menubot` · `.menubot auto` · `.menubot <token>` · `.menubot use <slot>` · `.menubot off`", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuauto$"))
    async def _menuauto_cmd(event):
        bc, uname = await get_or_start_menu_bot(client)
        if not bc or not uname:
            return await event.edit("❌ No assistant bot connected yet.", link_preview=False)
        await event.edit(f"⚙️ Enabling `/setinline` + feedback on `@{uname}`…")
        ok, why = await bf_enable_inline(client, uname)
        return await event.edit(f"✅ Inline enabled on `@{uname}`!" if ok else f"❌ `{why}`", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menupic(?:\s+([\s\S]+))?$"))
    async def _menupic_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip()
        cfg = menu_cfg_load()
        if not arg:
            pool = list_wallpapers(cfg)
            return await event.edit(
                f"🖼 **Wallpapers:** `{len(pool)}` active (mode: `{cfg['wall_mode']}`)\n"
                "Tip: use `.menuwall add <url|pin.it|reply>` for multi-wallpaper rotation!\nClear: `.menupic off`",
                link_preview=False,
            )
        if arg.lower() in ("off", "none", "clear", "reset"):
            cfg["pic"] = ""
            cfg["wall_mode"] = "off"
            menu_cfg_save(cfg)
            return await event.edit("✅ Menu wallpaper turned **OFF** (clean text card mode).", link_preview=False)
        if not _is_valid_pic_url(arg):
            return await event.edit("❌ Pass a public `https://` image URL (or `pin.it` link).", link_preview=False)
        cfg["pic"] = arg
        cfg["wall_mode"] = "fixed"
        pool = list_wallpapers(cfg)
        cfg["wall_fixed"] = max(0, len(pool) - 1)
        cfg["wall_idx"] = cfg["wall_fixed"]
        menu_cfg_save(cfg)
        await event.edit("✅ **Banner updated & locked!** Type `.menu` (or `.menuwall mode next` to rotate).", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menulayout(?:\s+(\d+)\s+(\d+))?$"))
    async def _menulayout_cmd(event):
        cfg = menu_cfg_load()
        r_s, c_s = event.pattern_match.group(1), event.pattern_match.group(2)
        if not r_s:
            return await event.edit(f"🗂 **Grid:** `{cfg['rows']} × {cfg['cols']}`\nUsage: `.menulayout <rows 2-8> <cols 1-3>`", link_preview=False)
        cfg["rows"] = max(2, min(8, int(r_s)))
        cfg["cols"] = max(1, min(3, int(c_s)))
        menu_cfg_save(cfg)
        await event.edit(f"✅ **Grid updated:** `{cfg['rows']} × {cfg['cols']}`", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menustyle(?:\s+(\S+))?$"))
    async def _menustyle_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip().lower()
        cfg = menu_cfg_load()
        if not arg or arg not in THEMES:
            return await event.edit(
                f"🎨 **Theme:** `{cfg['theme']}`\nChoose: `.menustyle royal` · `.menustyle cyber` · `.menustyle compact`",
                link_preview=False,
            )
        cfg["theme"] = arg
        menu_cfg_save(cfg)
        await event.edit(f"✅ **Theme → `{arg.upper()}`!**", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menutitle(?:\s+([\s\S]+))?$"))
    async def _menutitle_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip()
        cfg = menu_cfg_load()
        if not arg:
            cur = brand_name(cfg) or "(hidden)"
            return await event.edit(f"🏷 **Name:** `{cur}`\nUsage: `.menuname <text|hide|show|reset>`", link_preview=False)
        low = arg.lower()
        if low in ("hide", "off"):
            cfg["show_title"] = False
            menu_cfg_save(cfg)
            return await event.edit("🙈 **Userbot name HIDDEN everywhere** (`.menu`, `.help`, `.alive`, `.stats`)!", link_preview=False)
        if low in ("show", "on"):
            cfg["show_title"] = True
            menu_cfg_save(cfg)
            return await event.edit(f"✅ **Userbot name VISIBLE:** `{_title(cfg)}`", link_preview=False)
        cfg["title"] = "" if low == "reset" else arg[:40]
        cfg["show_title"] = True
        menu_cfg_save(cfg)
        await event.edit(f"✅ **Name updated → `{_title(cfg)}`** (applied to `.menu`, `.help`, `.alive`, `.stats`!)", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuname(?:\s+([\s\S]+))?$"))
    async def _menuname_cmd(event):
        await _menutitle_cmd(event)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuver(?:\s+(\S+))?$"))
    async def _menuver_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip().lower()
        cfg = menu_cfg_load()
        if arg in ("off", "hide", "0", "false"):
            cfg["show_version"] = False
            menu_cfg_save(cfg)
            return await event.edit("🙈 **Version HIDDEN everywhere** (`.menu`, `.help`, `.alive`, `.stats`, `.version`)!", link_preview=False)
        if arg in ("on", "show", "1", "true"):
            cfg["show_version"] = True
            menu_cfg_save(cfg)
            return await event.edit(f"✅ **Version VISIBLE:** `v{BOT_VERSION}`", link_preview=False)
        if arg == "toggle":
            cfg["show_version"] = not bool(cfg.get("show_version", True))
            menu_cfg_save(cfg)
            return await event.edit(
                f"{'✅ Version VISIBLE' if cfg['show_version'] else '🙈 Version HIDDEN'}", link_preview=False
            )
        st = f"ON (`v{BOT_VERSION}`)" if cfg.get("show_version", True) else "HIDDEN 🙈"
        return await event.edit(f"🔖 **Version display:** {st}\nUsage: `.menuver off` · `.menuver on` · `.menuver toggle`", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuicon(?:\s+([\s\S]+))?$"))
    async def _menuicon_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip()
        cfg = menu_cfg_load()
        if not arg:
            st = f"`{brand_icon(cfg, '👑')}`" if cfg.get("show_icon", True) else "HIDDEN 🙈"
            return await event.edit(f"👑 **Brand icon:** {st}\nUsage: `.menuicon ⚡` · `.menuicon off` · `.menuicon reset`", link_preview=False)
        low = arg.lower()
        if low in ("off", "hide", "none"):
            cfg["show_icon"] = False
            menu_cfg_save(cfg)
            return await event.edit("🙈 **Brand icon HIDDEN!**", link_preview=False)
        if low in ("on", "show"):
            cfg["show_icon"] = True
            menu_cfg_save(cfg)
            return await event.edit(f"✅ **Brand icon VISIBLE:** `{brand_icon(cfg, '👑')}`", link_preview=False)
        if low == "reset":
            cfg["custom_icon"] = "👑"
            cfg["show_icon"] = True
            menu_cfg_save(cfg)
            return await event.edit("♻️ **Brand icon reset → `👑`**", link_preview=False)
        cfg["custom_icon"] = arg[:8]
        cfg["show_icon"] = True
        menu_cfg_save(cfg)
        return await event.edit(f"✅ **Brand icon → `{cfg['custom_icon']}`**", link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menusub(?:\s+([\s\S]+))?$"))
    async def _menusub_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip()
        cfg = menu_cfg_load()
        if not arg:
            cur = cfg.get("custom_sub") or "(default)"
            return await event.edit(f"📝 **Subtitle/Quote:** `{cur}`\nUsage: `.menusub Private Panel` · `.menusub off` · `.menusub reset`", link_preview=False)
        low = arg.lower()
        if low in ("off", "hide", "none"):
            cfg["show_tagline"] = False
            menu_cfg_save(cfg)
            return await event.edit("🙈 **Subtitle/Quote HIDDEN!**", link_preview=False)
        if low == "reset":
            cfg["custom_sub"] = ""
            cfg["show_tagline"] = True
            menu_cfg_save(cfg)
            return await event.edit("♻️ **Subtitle reset!**", link_preview=False)
        cfg["custom_sub"] = arg[:80]
        cfg["show_tagline"] = True
        menu_cfg_save(cfg)
        return await event.edit(f"✅ **Subtitle → `{cfg['custom_sub']}`**", link_preview=False)

    def _privacy_status_text(cfg: Dict[str, Any]) -> str:
        th = _theme(cfg)
        b_name = brand_name(cfg) or "HIDDEN 🙈"
        b_ver = brand_version(cfg) or "HIDDEN 🙈"
        lines = [
            f"{th['top']}",
            "   🥷  **PRIVACY & BRANDING STATUS**",
            f"{th['bot']}",
            f"{th['tree_top']} **Name**    : `{b_name}`",
            f"{th['tree_mid']} **Version** : `{b_ver}`",
            f"{th['tree_end']} **Icon**    : `{brand_icon(cfg, '👑') or 'HIDDEN 🙈'}`",
            th["div"],
        ]
        items = [f"{'✅' if cfg.get(ck, True) else '🙈'} `{sk}`" for sk, ck, _ in PRIVACY_FIELDS]
        for i in range(0, len(items), 3):
            lines.append("  ".join(items[i : i + 3]))
        lines += [
            th["div"],
            "• `.menuhide name|ver|owner|mods|cmds|uptime|wall|counts|shield|quote|icon|caption|all`",
            "• `.menushow <item|all>` · `.menupreset normal|minimal|stealth|brand`",
            "• `.menuname <text|hide|reset>` · `.menuicon <emoji|off>` · `.menusub <text|off>`",
        ]
        return "\n".join(lines)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuprivacy$"))
    async def _menuprivacy_cmd(event):
        return await event.edit(_privacy_status_text(menu_cfg_load()), link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menuhide(?:\s+([\s\S]+))?$"))
    async def _menuhide_cmd(event):
        raw = (event.pattern_match.group(1) or "").strip().lower()
        cfg = menu_cfg_load()
        if not raw or raw == "status":
            return await event.edit(_privacy_status_text(cfg), link_preview=False)
        tokens = raw.split()
        if "all" in tokens:
            for _sk, ck, _ in PRIVACY_FIELDS:
                cfg[ck] = False
            menu_cfg_save(cfg)
            return await event.edit("🥷 **STEALTH ON — ALL text, name, version & badges HIDDEN!**\n(Pure wallpaper + colored buttons! Restore: `.menushow all`)", link_preview=False)
        if "none" in tokens:
            for _sk, ck, _ in PRIVACY_FIELDS:
                cfg[ck] = True
            menu_cfg_save(cfg)
            return await event.edit("✅ **Everything VISIBLE again!**", link_preview=False)
        hidden, unknown = [], []
        for tk in tokens:
            ck = resolve_privacy_key(tk)
            if ck:
                cfg[ck] = False
                hidden.append(tk)
            else:
                unknown.append(tk)
        menu_cfg_save(cfg)
        msg = f"🙈 **Hidden:** {', '.join(f'`{x}`' for x in hidden)}" if hidden else ""
        if unknown:
            msg += ("\n" if msg else "") + f"⚠️ Unknown: {', '.join(f'`{x}`' for x in unknown)}"
        return await event.edit(msg or _privacy_status_text(cfg), link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menushow(?:\s+([\s\S]+))?$"))
    async def _menushow_cmd(event):
        raw = (event.pattern_match.group(1) or "").strip().lower()
        cfg = menu_cfg_load()
        if not raw or raw == "all":
            for _sk, ck, _ in PRIVACY_FIELDS:
                cfg[ck] = True
            menu_cfg_save(cfg)
            return await event.edit("✅ **Everything VISIBLE again!**", link_preview=False)
        shown, unknown = [], []
        for tk in raw.split():
            ck = resolve_privacy_key(tk)
            if ck:
                cfg[ck] = True
                shown.append(tk)
            else:
                unknown.append(tk)
        menu_cfg_save(cfg)
        msg = f"✅ **Shown:** {', '.join(f'`{x}`' for x in shown)}" if shown else ""
        if unknown:
            msg += ("\n" if msg else "") + f"⚠️ Unknown: {', '.join(f'`{x}`' for x in unknown)}"
        return await event.edit(msg or _privacy_status_text(cfg), link_preview=False)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menupreset(?:\s+(\S+))?$"))
    async def _menupreset_cmd(event):
        arg = (event.pattern_match.group(1) or "").strip().lower()
        if not arg or arg not in PRESET_CONFIGS:
            return await event.edit(
                "🎛 **Presets:**\n"
                "• `.menupreset normal` — full clean card + counts\n"
                "• `.menupreset minimal` — name only (no version/stats/counts)\n"
                "• `.menupreset stealth` — pure wallpaper + colored buttons (**ZERO text**)\n"
                "• `.menupreset brand` — custom name + custom subtitle only",
                link_preview=False,
            )
        _ok, cfg = apply_brand_preset(arg)
        return await event.edit(f"✅ **Preset → `{arg.upper()}`!** Run `.menu` to preview.", link_preview=False)

    schedule_menu_bot_warmup(client)
