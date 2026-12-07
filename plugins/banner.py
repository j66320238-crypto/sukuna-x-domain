# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, load_store/save_store …)

# ============================================================================
#  SECTION: BANNER — menu banner system (v7.13 VICTOR PACK)
#  Standalone Victor userbot (fun.py) ke banner/rembanner ka port.
#
#    .banner (reply photo/video) → menu ke saath bhejne wala banner set
#    .bannercap <caption>        → banner ke saath jo caption jata hai
#    .rembanner                  → banner hatao
#
#  Tech: banner Saved Messages me forward karke uska (chat_id, msg_id)
#  yaad rakha jata hai — restart-proof (data/banner.json). .banner send
#  karte waqt wahi media copy hota hai (re-download nahi).
# ============================================================================

_BANNER_STORE = "banner"            # data/banner.json


def register_banner(client):

    _bn = load_store(_BANNER_STORE, {})
    if not isinstance(_bn, dict):
        _bn = {}
    _bn.setdefault("chat_id", None)      # saved-messages chat id
    _bn.setdefault("msg_id", None)       # banner message id
    _bn.setdefault("caption", "")        # custom caption

    def _persist():
        save_store(_BANNER_STORE, _bn)

    # ── .banner — set via reply ──────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.banner\s*$"))
    @client.flood_safe
    async def _cmd_banner(event):
        reply = await event.get_reply_message()
        if not reply or not reply.media:
            return await event.edit("❌ **BANNER** — kisi photo/video/sticker par reply karke "
                                    "`.banner`")
        await event.edit("⏳ Saving banner…")
        try:
            try:
                saved = await reply.forward_to("me")
            except Exception:
                data = await reply.download_media(file=bytes)
                if not data:
                    return await event.edit("❌ Media download fail.")
                bio = io.BytesIO(data)
                bio.name = "banner"
                saved = await client.send_file("me", bio)
            _bn["chat_id"] = saved.chat_id
            _bn["msg_id"] = saved.id
            _persist()
            await event.edit(f"🖼️ **BANNER SET** — msg `{saved.id}`\n"
                             f"┃ caption: `.bannercap <text>` · hatao: `.rembanner`")
        except FloodWaitError as fw:
            note_flood(fw.seconds)
            await asyncio.sleep(fw.seconds + 1)
        except Exception as e:
            await event.edit(f"❌ Banner save fail: `{str(e)[:60]}`")

    # ── .bannercap — caption set ─────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.bannercap(?:\s+([\s\S]+))?$"))
    @client.flood_safe
    async def _cmd_bannercap(event):
        cap = (event.pattern_match.group(1) or "").strip()
        _bn["caption"] = cap[:1000]
        _persist()
        shown = cap[:60] if cap else "(default)"
        await event.edit(f"✅ **BANNER CAPTION** → {shown}")

    # ── .rembanner ───────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.rembanner\s*$"))
    @client.flood_safe
    async def _cmd_rembanner(event):
        if not _bn.get("msg_id"):
            return await event.edit("📭 Koi banner set nahi hai.")
        try:
            await client.delete_messages(_bn["chat_id"], [_bn["msg_id"]])
        except Exception:
            pass
        _bn["chat_id"] = None
        _bn["msg_id"] = None
        _persist()
        await event.edit("🗑️ **BANNER REMOVED**")

    # ── .bannersend — banner manually bhejo (test) ───────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.bannersend\s*$"))
    @client.flood_safe
    async def _cmd_bannersend(event):
        if not _bn.get("msg_id"):
            return await event.edit("📭 Pehle `.banner` (reply) se set karo.")
        try:
            msg = await client.get_messages(_bn["chat_id"], ids=_bn["msg_id"])
            if not msg or not msg.media:
                return await event.edit("❌ Saved banner delete ho chuka — dobara `.banner`.")
            cap = _bn.get("caption") or "⚡ SUKUNA-X DOMAIN"
            await client.send_file(event.chat_id, file=msg.media, caption=cap)
            try:
                await event.delete()
            except Exception:
                pass
        except Exception as e:
            await event.edit(f"❌ Banner send fail: `{str(e)[:60]}`")

    # ── menu integration: .menu ke thik baad banner ──────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.menu$"))
    async def _menu_banner(event):
        """core/ui.py ke .menu ke baad chalega — banner attach karo.

        Handler order alphabetical (plugins loader) — banner < ui ke
        builtin .menu se pehle register ho sakta hai, isliye sirf
        sleep karke attach karte hain (edit conflict nahi hota).
        """
        if not _bn.get("msg_id"):
            return
        try:
            await asyncio.sleep(0.8)          # menu render ho jaane do
            msg = await client.get_messages(_bn["chat_id"], ids=_bn["msg_id"])
            if msg and msg.media:
                cap = _bn.get("caption") or "⚡ SUKUNA-X DOMAIN"
                await client.send_file(event.chat_id, file=msg.media, caption=cap)
        except Exception as e:
            log.debug("[banner] menu attach: %s", e)


COMMANDS_BANNER = {
    "description": "Menu Banner (Victor Pack)",
    "commands": [
        (".banner (reply media)", "menu banner set — photo/video reply karke"),
        (".bannercap <text>", "banner caption change"),
        (".bannersend", "banner abhi manually bhejo (test)"),
        (".rembanner", "banner hatao"),
    ],
}
