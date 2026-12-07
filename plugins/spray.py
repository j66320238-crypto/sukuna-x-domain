# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, safe_sleep, note_flood, load_store/save_store …)

# ============================================================================
#  SECTION: SPRAY — continuous text/emoji flood engine (v7.13 VICTOR PACK)
#  Standalone Victor userbot (fun.py) se port — Sukuna safety ke saath.
#
#    .spray <text>       → current chat me continuous spam (INFINITE)
#    .spray <n>x <text>  → exactly n messages, phir khud band
#    .spray stop / .dspray / .stopspray → spray band
#    .spraylist          → kahan kahan spray chal raha hai
#
#  Safety: throttle() pacing + FloodWait auto-sleep + note_flood() shield.
#  Ek chat me ek spray — dobara .spray = running spray ka text UPDATE.
# ============================================================================

_SPRAY_TASKS = {}          # chat_id → {"task": Task, "text": str, "count": int|None, "sent": int}
_SPRAY_KEY = "spray_{chat}"    # stop_processes key prefix


def register_spray(client):

    async def _spray_loop(chat, text, limit):
        """Ek chat ka spray loop — limit None = infinite."""
        sent = 0
        key = _SPRAY_KEY.format(chat=chat)
        try:
            while True:
                if limit is not None and sent >= limit:
                    break
                try:
                    await throttle("send")
                    await client.send_message(chat, text, link_preview=False)
                    sent += 1
                except FloodWaitError as fw:
                    note_flood(fw.seconds)          # 🛡 shield pacing tight karega
                    await asyncio.sleep(fw.seconds + 1)
                    continue
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    log.debug("[spray] send fail (%s): %s", chat, e)
                    await asyncio.sleep(1)
                    # spam-block gaya toh maar do, warna hamesha ghoomta rahega
                    if sent == 0 and limit is None:
                        break
                    continue
                await safe_sleep(0.05)
                if sent % 10 == 0:
                    await asyncio.sleep(0)          # event-loop breathing
        except asyncio.CancelledError:
            raise
        finally:
            stop_processes.pop(key, None)
            _SPRAY_TASKS.pop(chat, None)

    def _stop_chat(chat):
        info = _SPRAY_TASKS.get(chat)
        if not info:
            return False
        t = info.get("task")
        if t and not t.done():
            t.cancel()
        _SPRAY_TASKS.pop(chat, None)
        return True

    # ── .spray — start / update / count-mode ─────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.spray(?:\s+([\s\S]+))?$"))
    @client.flood_safe
    async def _cmd_spray(event):
        arg = (event.pattern_match.group(1) or "").strip()
        chat = event.chat_id

        if not arg or arg.lower() in ("stop", "off"):
            return await event.edit(
                "💣 **SPRAY — usage**\n"
                "┃ `.spray <text>` — infinite (jab tak `.dspray` na ho)\n"
                "┃ `.spray 10x <text>` — sirf 10 messages\n"
                "┃ `.dspray` / `.spray stop` — band\n"
                "┃ `.spraylist` — running sprays")

        # running spray → text/count update
        if chat in _SPRAY_TASKS:
            return await _update(event, chat, arg)

        # "<n>x <text>" count mode
        limit = None
        m = re.match(r"^(\d{1,4})x\s+([\s\S]+)$", arg)
        if m:
            limit = safe_cap(max(1, int(m.group(1))))
            text = m.group(2).strip()
        else:
            text = arg
        if not text:
            return await event.edit("❌ Text do: `.spray <text>`")
        if len(text) > 4000:
            text = text[:4000]

        key = _SPRAY_KEY.format(chat=chat)
        task = asyncio.create_task(_spray_loop(chat, text, limit))
        stop_processes[key] = task
        _SPRAY_TASKS[chat] = {"task": task, "text": text, "count": limit, "sent": 0}
        label = f"`{limit}x`" if limit else "**INFINITE**"
        await event.edit(f"💣 **SPRAY** ON — {label}\n"
                         f"┃ band: `.dspray` · sab: `.spray stop`", link_preview=False)

    async def _update(event, chat, arg):
        """Running spray ka text/count badlo — restart without losing slot."""
        info = _SPRAY_TASKS.get(chat)
        m = re.match(r"^(\d{1,4})x\s+([\s\S]+)$", arg)
        if m:
            limit = safe_cap(max(1, int(m.group(1))))
            text = m.group(2).strip()
        else:
            limit, text = None, arg
        if len(text) > 4000:
            text = text[:4000]
        _stop_chat(chat)
        key = _SPRAY_KEY.format(chat=chat)
        task = asyncio.create_task(_spray_loop(chat, text, limit))
        stop_processes[key] = task
        _SPRAY_TASKS[chat] = {"task": task, "text": text, "count": limit, "sent": 0}
        label = f"`{limit}x`" if limit else "**INFINITE**"
        await event.edit(f"♻️ **SPRAY** updated → {label}", link_preview=False)

    # ── .dspray / .stopspray — stop (this chat) ──────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:dspray|stopspray)\s*$"))
    @client.flood_safe
    async def _cmd_dspray(event):
        if _stop_chat(event.chat_id):
            await event.edit("🛑 **SPRAY** OFF — is chat me band.")
        else:
            await event.edit("📭 Is chat me koi spray chal nahi raha.")

    # ── .spraystopall — har jagah band ───────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:spraystopall|stopsprayall)\s*$"))
    @client.flood_safe
    async def _cmd_spraystopall(event):
        if not _SPRAY_TASKS:
            return await event.edit("📭 Kahin koi spray active nahi.")
        n = len(_SPRAY_TASKS)
        for chat in list(_SPRAY_TASKS.keys()):
            _stop_chat(chat)
        await event.edit(f"🛑 **SPRAY** — {n} chat(s) me sab band.")

    # ── .spraylist — running dashboard ───────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.spraylist\s*$"))
    @client.flood_safe
    async def _cmd_spraylist(event):
        if not _SPRAY_TASKS:
            return await event.edit("📭 Koi spray active nahi.")
        lines = ["✦ ━〔 💣 RUNNING SPRAYS 〕━ ✦"]
        for chat, info in _SPRAY_TASKS.items():
            label = f"{info['count']}x" if info.get("count") else "∞"
            preview = info.get("text", "")[:40].replace("\n", " ")
            lines.append(f"┃ `{chat}` — {label} · {preview}…")
        lines.append("✦ band: `.dspray` (yahin) · `.spraystopall` ✦")
        await event.edit("\n".join(lines), link_preview=False)


COMMANDS_SPRAY = {
    "description": "Spray Engine (Victor Pack)",
    "commands": [
        (".spray <text>", "infinite continuous spray (jab tak .dspray na ho)"),
        (".spray <n>x <text>", "count-limited spray — n messages phir auto-stop"),
        (".dspray / .stopspray / .spray stop", "is chat ka spray band"),
        (".spraystopall / .stopsprayall", "sab chats me spray band"),
        (".spraylist", "running sprays ka dashboard"),
    ],
}
