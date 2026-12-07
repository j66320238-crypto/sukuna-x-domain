# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, _web_get …)

# ============================================================================
#  SECTION: VICTOR TOOLS — standalone fun.py ke bache hue tools (v7.13)
#  Jo commands repo me pehle se NAHI the, sirf wahi yahan:
#
#    .style <text>   → ek hi message me 4 text formats
#    .emoji <text>   → text ke saath random emoji-blast
#    .throw (reply)  → user ko group se kick (admin.py .kick ka alias+)
#    .status         → quick userbot status card (ping + uptime + version)
#
#  Skipped (repo me already better versions hain):
#    .ping/.flip/.dice → misc.py/fun.py/animations.py
#    .fancy → party.py · .tts/.qrcode/.calc/.weather/.shorten → tools/misc/net
#    .music → music.py (JioSaavn) + yt-dlp engine
#    .info/.id/.sg → info.py · .clone/.revert → profile.py (backup ke saath)
#    .purge/.kick/.lock → admin.py · .mute → mute.py (global auto-delete)
#    .notesadd → chat.py .savenote (per-chat, reply-based — behtar)
# ============================================================================

from telethon.errors import UserAdminInvalidError, ChatAdminRequiredError


def register_victor(client):

    _STYLE_MAP = {
        "bold":       lambda t: f"**{t}**",
        "italic":     lambda t: f"__{t}__",
        "code":       lambda t: f"`{t}`",
        "strike":     lambda t: f"~~{t}~~",
        "underline":  lambda t: f"--{t}--",
        "spoiler":    lambda t: f"||{t}||",
    }

    _EMOJI_POOL = ["🔥", "❤️", "✨", "⚡", "💥", "🌟", "💫", "🎯", "💎", "🦋",
                   "🌈", "🧨", "🎆", "👑", "🌸", "🪄", "🩸", "😈", "👻", "🥶"]

    # ── .style — multi-format text ───────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.style(?:\s+([\s\S]+))?$"))
    @client.flood_safe
    async def _cmd_style(event):
        t = (event.pattern_match.group(1) or "").strip()
        if not t:
            return await event.edit("❌ `.style <text>`")
        t = t[:1500]
        lines = [f"✦ ━〔 🎨 STYLE 〕━ ✦"]
        for label, fn in _STYLE_MAP.items():
            lines.append(f"┃ {label:<9} → {fn(t)}")
        lines.append("✦ copy-paste jo pasand aaye ✦")
        await event.edit("\n".join(lines), link_preview=False)

    # ── .emoji — text + emoji blast ──────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.emoji(?:\s+([\s\S]+))?$"))
    @client.flood_safe
    async def _cmd_emoji(event):
        t = (event.pattern_match.group(1) or "").strip()
        if not t:
            return await event.edit("❌ `.emoji <text>`")
        blast = "".join(random.choice(_EMOJI_POOL) for _ in range(8))
        await event.edit(f"{t[:2000]} {blast}")

    # ── .throw — kick alias ──────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.throw(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_throw(event):
        if not event.is_group:
            return await event.edit("⚠️ Group only.")
        reply = await event.get_reply_message()
        target = None
        name = "User"
        if reply and reply.sender_id:
            target = reply.sender_id
            try:
                s = await reply.get_sender()
                name = getattr(s, "first_name", None) or "User"
            except Exception:
                pass
        else:
            a = (event.pattern_match.group(1) or "").strip().lstrip("@")
            if a:
                if a.isdigit():
                    target = int(a)
                else:
                    try:
                        ent = await client.get_entity(a)
                        target = getattr(ent, "id", None)
                    except Exception:
                        pass
        if not target:
            return await event.edit("❌ Reply karo ya uid/@user do.")
        try:
            me = (await client.get_me()).id
            if target == me:
                return await event.edit("🙃 Khud ko throw? Nahi.")
            if target == OWNER_ID:
                return await event.edit("🛡 Owner ko nahi.")
            await client.kick_participant(event.chat_id, target)
            await event.edit(f"👞 **THROWN** — {name} (`{target}`)")
        except (UserAdminInvalidError, ChatAdminRequiredError):
            await event.edit("❌ Mujhe admin rights chahiye (ban users).")
        except Exception as e:
            await event.edit(f"❌ Throw fail: `{str(e)[:60]}`")

    # ── .status — quick status card ──────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.status\s*$"))
    @client.flood_safe
    async def _cmd_status(event):
        t0 = time.time()
        try:
            await client.get_me()
            ping = int((time.time() - t0) * 1000)
        except Exception:
            ping = -1
        up = _fmt_uptime(time.time() - START_TIME)
        safe = "ON 🛡" if safe_mode_on() else "OFF ⚡"
        await event.edit(
            f"✦ ━〔 📊 STATUS 〕━ ✦\n"
            f"┃ ⏱ Uptime → {up}\n"
            f"┃ 🏓 Ping → `{ping} ms`\n"
            f"┃ 🛡 Safe mode → {safe}\n"
            f"┃ 🩸 Version → v{BOT_VERSION}\n"
            f"✦ detailed: `.stats` ✦", link_preview=False)


COMMANDS_VICTOR = {
    "description": "Victor Tools (fun.py port)",
    "commands": [
        (".style <text>", "ek message me 6 text formats (bold/italic/code/…)"),
        (".emoji <text>", "text ke saath random emoji blast"),
        (".throw (reply|uid|@user)", "user ko group se kick (admin needed)"),
        (".status", "quick status — ping + uptime + version"),
    ],
}
