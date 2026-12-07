# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, note_flood, load_store/save_store …)

# ============================================================================
#  SECTION: AUTOREACT — auto reaction system (v7.13 VICTOR PACK)
#  Standalone Victor userbot (fun.py) se port — Sukuna safety ke saath.
#
#    .ar <emoji>          → apne HAR outgoing message par auto-react
#    .ar                  → status
#    .sar                 → auto-react band
#    .arlist              → active chats + emoji
#
#  Modes (per-chat ya sab jagah):
#    .ar <emoji>          → is chat me
#    .ar all <emoji>      → har chat me
#  Plus: .arscan — kisi AUR ke message par react karo (reply):
#    .arscan <emoji> (reply) → replied message par us user ke emoji se react
#
#  Tech: messages.SendReactionRequest. Premium-anonymous note: reaction
#  "via userbot" dikhta hai — koi bot-tag nahi.
# ============================================================================

from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.types import ReactionEmoji

_AR_STORE = "autoreact"           # data/autoreact.json

_EMOJI_OK = re.compile(r"^(?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u2190-\u21FF\u2B00-\u2BFF]"
                       r"[\U0001F1E6-\U0001F1FF]{1,2}|[\u2764\u2665](?:\uFE0F|\u200D\U0001F525)?"
                       r"|[0-9#\*]\uFE0F?\u20E3|[\u00A9\u00AE]\uFE0F?)$")


def _valid_emoji(e: str) -> bool:
    return bool(e) and len(e) <= 12 and bool(_EMOJI_OK.match(e.strip()))


def register_autoreact(client):

    _ar = load_store(_AR_STORE, {})
    if not isinstance(_ar, dict):
        _ar = {}
    _ar.setdefault("chats", {})       # { "chat_id": "emoji" }
    _ar.setdefault("all", "")         # sab chats ka emoji ("" = off)

    def _persist():
        save_store(_AR_STORE, _ar)

    def _emoji_for(chat_id):
        if _ar.get("all"):
            return _ar["all"]
        return _ar["chats"].get(str(chat_id), "")

    async def _react(chat_id, msg_id, emoji):
        try:
            await client(SendReactionRequest(
                peer=chat_id, msg_id=msg_id,
                reaction=[ReactionEmoji(emoticon=emoji)]))
            return True
        except FloodWaitError as fw:
            note_flood(fw.seconds)
            await asyncio.sleep(fw.seconds + 1)
            return False
        except Exception:
            return False

    # ── .ar — set / status ───────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.ar(?:\s+([\s\S]+))?$"))
    @client.flood_safe
    async def _cmd_ar(event):
        arg = (event.pattern_match.group(1) or "").strip()
        chat = event.chat_id

        if not arg:
            cur = _emoji_for(chat)
            if cur:
                return await event.edit(f"✅ **AUTO-REACT** ON — {cur} (is chat)\n"
                                        f"┃ band: `.sar`")
            if _ar.get("all"):
                return await event.edit(f"✅ **AUTO-REACT** ON — {_ar['all']} (ALL chats)\n"
                                        f"┃ is-chat override: `.ar <emoji>` · band: `.sar all`")
            return await event.edit(
                "❤️ **AUTO-REACT — usage**\n"
                "┃ `.ar <emoji>` — is chat me apne har message par react\n"
                "┃ `.ar all <emoji>` — har chat me\n"
                "┃ `.sar` — is chat band · `.sar all` — sab band\n"
                "┃ `.arlist` — active chats")

        # .ar all <emoji>
        if arg.lower().startswith("all"):
            emoji = arg[3:].strip()
            if not _valid_emoji(emoji):
                return await event.edit("❌ Valid emoji do — e.g. `.ar all ❤️`")
            _ar["all"] = emoji
            _persist()
            return await event.edit(f"✅ **AUTO-REACT** ALL — {emoji}")

        emoji = arg.strip()
        if not _valid_emoji(emoji):
            return await event.edit("❌ Valid single emoji do — e.g. `.ar ❤️`")
        _ar["chats"][str(chat)] = emoji
        _persist()
        await event.edit(f"✅ **AUTO-REACT** ON — {emoji} (is chat)")

    # ── .sar — stop ──────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sar(?:\s+(all))?\s*$"))
    @client.flood_safe
    async def _cmd_sar(event):
        if event.pattern_match.group(1):          # .sar all
            n = len(_ar.get("chats", {}))
            _ar["all"] = ""
            _ar["chats"] = {}
            _persist()
            return await event.edit(f"🛑 **AUTO-REACT** — sab band ({n} chat override clear).")
        chat = event.chat_id
        if _ar["chats"].pop(str(chat), None):
            _persist()
            return await event.edit("🛑 **AUTO-REACT** OFF — is chat me.")
        if _ar.get("all"):
            # all-mode tha → is chat ko exception bana do
            _ar["chats"][str(chat)] = "-"
            _persist()
            return await event.edit("🛑 **AUTO-REACT** OFF — is chat me (all-mode exception).")
        await event.edit("📭 Is chat me auto-react on tha hi nahi.")

    # ── .arlist ──────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.arlist\s*$"))
    @client.flood_safe
    async def _cmd_arlist(event):
        if not _ar.get("all") and not _ar.get("chats"):
            return await event.edit("📭 Koi auto-react active nahi.")
        lines = ["✦ ━〔 ❤️ AUTO-REACT 〕━ ✦"]
        if _ar.get("all"):
            lines.append(f"┃ ALL chats → {_ar['all']}")
        for cid, emo in _ar.get("chats", {}).items():
            if emo and emo != "-":
                lines.append(f"┃ `{cid}` → {emo}")
        lines.append("✦ band: `.sar` (yahin) · `.sar all` ✦")
        await event.edit("\n".join(lines), link_preview=False)

    # ── .arscan (reply) — replied message par react ──────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.arscan(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_arscan(event):
        emoji = (event.pattern_match.group(1) or "👍").strip()
        if not _valid_emoji(emoji):
            return await event.edit("❌ Valid emoji do — e.g. `.arscan 🔥` (reply)")
        reply = await event.get_reply_message()
        if not reply or not reply.id:
            return await event.edit("❌ Reply to a message → `.arscan <emoji>`")
        if await _react(event.chat_id, reply.id, emoji):
            await event.edit(f"✅ Reacted {emoji}")
        else:
            await event.edit("❌ React fail — maybe no reaction rights here.")

    # ── the watcher — apne outgoing messages par react ───────────────────
    @client.on(events.NewMessage(outgoing=True))
    async def _ar_watch(event):
        try:
            if not event.id or not event.chat_id:
                return
            # command messages par react mat karo (spam of hearts on .menu etc)
            txt = (event.raw_text or "").strip()
            if txt.startswith((".", "!")):
                return
            emoji = _emoji_for(event.chat_id)
            if not emoji or emoji == "-":
                return
            await asyncio.sleep(0.15)            # message settle
            await _react(event.chat_id, event.id, emoji)
        except Exception as e:
            log.debug("[autoreact] watcher: %s", e)


COMMANDS_AUTOREACT = {
    "description": "Auto React (Victor Pack)",
    "commands": [
        (".ar <emoji>", "is chat me apne har message par auto reaction"),
        (".ar all <emoji>", "sab chats me auto reaction"),
        (".ar", "status"),
        (".sar", "is chat me band"),
        (".sar all", "sab jagah band"),
        (".arlist", "active chats + emoji list"),
        (".arscan <emoji> (reply)", "replied message par ek react"),
    ],
}
