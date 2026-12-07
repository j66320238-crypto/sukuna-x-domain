# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, safe_sleep, note_flood, load_store/save_store …)

# ============================================================================
#  SECTION: FASTGC — animated group-title engine (v7.13 VICTOR PACK)
#  Standalone Victor userbot (fun.py) se port — Sukuna safety ke saath.
#
#    .fastgc set <title {emoji}>  → title me {emoji} rotate hota rehta hai
#    .fastgc stop                 → animation band, apna title wapas
#    .fastgc status               → state dekho
#
#  Tech: channels.EditTitleRequest (supergroup) / messages.EditChatTitleRequest
#  (basic group) — dono fallback ke saath. Interval safe_sleep() se pacing,
#  FloodWait par note_flood() + auto-sleep. Per-chat one animation.
#  ⚠️ Admin (change title) right chahiye.
# ============================================================================

from telethon.tl.functions.channels import EditTitleRequest
from telethon.tl.functions.messages import EditChatTitleRequest

_FG_STORE = "fastgc"                  # data/fastgc.json

_GC_EMOJIS = [
    "❤️", "🧡", "💛", "💚", "💙", "💜",
    "🖤", "🤍", "🤎", "🩷", "🩵", "🩶",
    "💖", "💘", "💝", "💗", "💓", "💞",
    "💕", "💟", "❣️", "🔥", "⚡", "✨",
]

_FG_MIN_INTERVAL = 1.2     # seconds — Telegram title-edit rate-limit friendly
_FG_TASKS = {}             # chat_id → Task


def register_fastgc(client):

    _fg = load_store(_FG_STORE, {})
    if not isinstance(_fg, dict):
        _fg = {}
    _fg.setdefault("chats", {})       # { "chat_id": {"template": str, "orig": str} }

    def _persist():
        save_store(_FG_STORE, _fg)

    async def _set_title(chat, title):
        safe = (title or "").strip()[:128]
        if not safe:
            return False
        try:
            await client(EditTitleRequest(channel=chat, title=safe))
            return True
        except Exception:
            try:
                await client(EditChatTitleRequest(chat_id=chat, title=safe))
                return True
            except FloodWaitError:
                raise
            except Exception as e:
                log.debug("[fastgc] title edit fail (%s): %s", chat, e)
                return False

    async def _fg_loop(chat, template, orig_title):
        key = f"fastgc_{chat}"
        try:
            while True:
                try:
                    emoji = random.choice(_GC_EMOJIS)
                    ok = await _set_title(chat, template.replace("{emoji}", emoji))
                    if not ok:
                        # rights gayi / chat gaya — band karo
                        break
                    await safe_sleep(_FG_MIN_INTERVAL)
                except FloodWaitError as fw:
                    note_flood(fw.seconds)
                    await asyncio.sleep(fw.seconds + 1)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    break
        except asyncio.CancelledError:
            raise
        finally:
            stop_processes.pop(key, None)
            _FG_TASKS.pop(chat, None)
            try:
                if orig_title:
                    await _set_title(chat, orig_title)   # original wapas
            except Exception:
                pass
            _fg["chats"].pop(str(chat), None)
            _persist()

    def _stop_chat(chat, restore=True):
        t = _FG_TASKS.get(chat)
        if not t:
            return False
        if not t.done():
            t.cancel()
        _FG_TASKS.pop(chat, None)
        return True

    # ── .fastgc ──────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.fastgc(?:\s+([\s\S]+))?$"))
    @client.flood_safe
    async def _cmd_fastgc(event):
        arg = (event.pattern_match.group(1) or "").strip()
        chat = event.chat_id

        if not arg:
            if chat in _FG_TASKS:
                info = _fg["chats"].get(str(chat), {})
                return await event.edit(
                    f"⚡ **FASTGC** already ON — `{info.get('template', '?')}`\n"
                    f"┃ band: `.fastgc stop`")
            return await event.edit(
                "⚡ **FASTGC — usage**\n"
                "┃ `.fastgc set Group {emoji} Rocks` — title animate\n"
                "┃ `{emoji}` ki jagah hearts/spark rotate hote hain\n"
                "┃ `.fastgc stop` — band + original title wapas\n"
                "┃ ⚠️ Admin (edit title) right chahiye")

        # ── stop ──
        if arg.lower() in ("stop", "off"):
            if _stop_chat(chat):
                await event.edit("🛑 **FASTGC** OFF — original title restore ho raha hai…")
            else:
                await event.edit("📭 Is chat me fastgc active nahi.")
            return

        # ── status ──
        if arg.lower() == "status":
            if not _FG_TASKS:
                return await event.edit("📭 Kahin fastgc active nahi.")
            lines = ["✦ ━〔 ⚡ ACTIVE FASTGC 〕━ ✦"]
            for c in _FG_TASKS:
                info = _fg["chats"].get(str(c), {})
                lines.append(f"┃ `{c}` — {info.get('template', '?')}")
            return await event.edit("\n".join(lines), link_preview=False)

        # ── set ──
        if arg.lower().startswith("set "):
            template = arg[4:].strip()
            if not template:
                return await event.edit("❌ `.fastgc set <title {emoji}>`")
            if "{emoji}" not in template:
                return await event.edit("❌ Template me `{emoji}` placeholder rakho —\n"
                                        "┃ e.g. `.fastgc set MY GC {emoji}`")
            if len(template) > 120:
                template = template[:120]
            # original title bacha lo (restore ke liye)
            orig = None
            try:
                full = await event.get_chat()
                orig = getattr(full, "title", None)
            except Exception:
                pass
            _stop_chat(chat, restore=False)
            key = f"fastgc_{chat}"
            task = asyncio.create_task(_fg_loop(chat, template, orig))
            stop_processes[key] = task
            _FG_TASKS[chat] = task
            _fg["chats"][str(chat)] = {"template": template, "orig": orig or ""}
            _persist()
            return await event.edit(f"⚡ **FASTGC** ON — `{template}`\n"
                                    f"┃ band: `.fastgc stop`", link_preview=False)

        await event.edit("❌ `.fastgc set <title {emoji}>` ya `.fastgc stop`")

    # ── .fastgcstopall ───────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.fastgcstopall\s*$"))
    @client.flood_safe
    async def _cmd_fgstopall(event):
        if not _FG_TASKS:
            return await event.edit("📭 Kahin fastgc active nahi.")
        n = len(_FG_TASKS)
        for c in list(_FG_TASKS.keys()):
            _stop_chat(c)
        await event.edit(f"🛑 **FASTGC** — {n} chat(s) me sab band.")


COMMANDS_FASTGC = {
    "description": "FastGC Title Anim (Victor Pack)",
    "commands": [
        (".fastgc set <title {emoji}>", "group title animate — {emoji} hearts se rotate"),
        (".fastgc stop", "band + original title wapas"),
        (".fastgc status", "active animations dekho"),
        (".fastgcstopall", "sab chats me band"),
    ],
}
