# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, safe_sleep, load_store/save_store, log …)

# ============================================================================
#  SECTION: REPLYRAID — auto-reply raid engine (v7.13 VICTOR PACK)
#  Standalone Victor userbot (fun.py) se port — Sukuna ke 6-layer safety
#  shield ke saath: throttle() + safe_sleep() + note_flood() + stop_processes.
#
#  Kaise kaam karta hai:
#    • Har mode ek TOGGLE hai — same target par dobara command = band
#    • Ek user par ek waqt me EK mode (spidey count-raid alag — wo stack hota hai)
#    • Target ke HAR incoming message par auto-reply jata hai
#    • Sab states persistent hain — restart ke baad bhi raids zinda
#    • Owner + SUDO users kabhi raid-target nahi ban sakte (self-preserve)
#
#  Modes:
#    reply  → custom/funny one-liners          (.replyraid / .rraid)
#    flag   → country-flag decorated frames    (.flag)
#    hrr    → decorative heart-art replies     (.hrr)
#    god    → 3x burst per message             (.replygod / .godraid)
#    frr    → funny reply + 🤣 react           (.frr)
#    spidey → custom text × N messages         (.replyspidey / .spidey)
#
#  ⚠️ Text slots USER-CONFIGURABLE hain (.setrraid) — defaults neutral
#     funny lines hain. Apne purane Victor-texts chahiye? .setrraid se bharo.
# ============================================================================

from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.types import ReactionEmoji

_RR_STORE = "replyraid"            # data/replyraid.json

_MODES = ("reply", "flag", "hrr", "god", "frr")

# ─── Default text slots (neutral — .setrraid se apne bharo) ───────────────
_DEFAULT_TEXTS = {
    "reply": [
        "😂 {name} — itna free kyu hai bhai?",
        "⚡ {name} ko Sukuna ne notice kar liya 🩸",
        "🥶 {name} — chill kar, poora group dekh raha hai",
        "👻 {name} — background me reh ja, yahan tera wakti nahi chalta",
        "🎯 {name} — ek number ka kaam kar raha hai, chalu dikha raha hai 😂",
        "🩸 SUKUNA DOMAIN me ghusa hai toh kaatega bhi — {name}, samjha?",
        "🍿 {name} ki baatein sun ke popcorn khatam ho gaya",
    ],
    "flag": [
        " ོ༘₊⁺🇮🇳 ₊⁺⋆.˚ {name} — INDIA waale chill kar rahe hain ོ༘₊⁺🇮🇳 ₊⁺⋆.˚",
        " ོ༘₊⁺🇯🇵 ₊⁺⋆.˚ {name} — JAPAN waale bhi hass rahe hain ོ༘₊⁺🇯🇵 ₊⁺⋆.˚",
        " ོ༘₊⁺🇺🇸 ₊⁺⋆.˚ {name} — USA waale bhi dekh rahe hain ོ༘₊⁺🇺🇸 ₊⁺⋆.˚",
        " ོ༘₊⁺🇬🇧 ₊⁺⋆.˚ {name} — UK waale bhi chill kar rahe hain ོ༘₊⁺🇬🇧 ₊⁺⋆.˚",
        " ོ༘₊⁺🇰🇷 ₊⁺⋆.˚ {name} — KOREA waale bhi jaan gaye ོ༘₊⁺🇰🇷 ₊⁺⋆.˚",
        " ོ༘₊⁺🇩🇪 ₊⁺⋆.˚ {name} — GERMANY waale bhi has rahe hain ོ༘₊⁺🇩🇪 ₊⁺⋆.˚",
    ],
    "hrr": [
        "𓂃˖˳·˖ ִֶָ ⋆❤️͙⋆ ִֶָ˖·˳˖𓂃 ִֶָ⁀➴༯ 👀 ִֶָ. ..𓂃 ࣪ ִֶָ🌈་༘࿐ 𝗦𝗨𝗞𝗨𝗡𝗔 𝗗𝗢𝗠𝗔𝗜𝗡 ⋆˚❤️ ݁˖⭑.ᐟ",
        "𓂃˖˳·˖ ִֶָ ⋆🧡͙⋆ ִֶָ˖·˳˖𓂃 ִֶָ⁀➴༯ sᴜᴋᴜɴᴀ ִֶָ. ..𓂃 ࣪ ִֶָ🌈་༘࿐ 𝗗𝗢𝗠𝗔𝗜𝗡 ⋆˚🧡 ݁˖⭑.ᐟ",
        "𓂃˖˳·˖ ִֶָ ⋆💛͙⋆ ִֶָ˖·˳˖𓂃 ִֶָ⁀➴༯ sᴜᴋᴜɴᴀ ִֶָ. ..𓂃 ࣪ ִֶָ🌈་༘࿐ 𝗗𝗢𝗠𝗔𝗜𝗡 ⋆˚💛 ݁˖⭑.ᐟ",
        "𓂃˖˳·˖ ִֶָ ⋆💚͙⋆ ִֶָ˖·˳˖𓂃 ִֶָ⁀➴༯ sᴜᴋᴜɴᴀ ִֶָ. ..𓂃 ࣪ ִֶָ🌈་༘࿐ 𝗗𝗢𝗠𝗔𝗜𝗡 ⋆˚💚 ݁˖⭑.ᐟ",
        "𓂃˖˳·˖ ִֶָ ⋆💙͙⋆ ִֶָ˖·˳˖𓂃 ִֶָ⁀➴༯ sᴜᴋᴜɴᴀ ִֶָ. ..𓂃 ࣪ ִֶָ🌈་༘࿐ 𝗗𝗢𝗠𝗔𝗜𝗡 ⋆˚💙 ݁˖⭑.ᐟ",
        "𓂃˖˳·˖ ִֶָ ⋆💜͙⋆ ִֶָ˖·˳˖𓂃 ִֶָ⁀➴༯ sᴜᴋᴜɴᴀ ִֶָ. ..𓂃 ࣪ ִֶָ🌈་༘࿐ 𝗗𝗢𝗠𝗔𝗜𝗡 ⋆˚💜 ݁˖⭑.ᐟ",
    ],
    "god": [
        "💥 {name} — GOD MODE activate, baat khatam 😤",
        "🔥 {name} ke liye triple treatment — sukuna special 🩸",
        "⚡ {name} — ek ka teen, offer sirf aaj ke liye 😂",
    ],
    "frr": [
        "🤣 {name} ne bola kuch? suna nahi, hasi aa gayi",
        "😂 {name} ki gravity hi alag hai bhai",
        "🤣 {name} — comedy show free me chal raha hai yahan?",
    ],
}

_MODE_TITLES = {
    "reply": "REPLY RAID",
    "flag": "FLAG RAID",
    "hrr": "HEART RAID",
    "god": "GOD RAID",
    "frr": "FUN RAID",
}

_GOD_BURST = 3            # god mode: replies per message
_GOD_GAP = 0.2            # god mode: burst gap (safe_sleep floors it)
_SPIDEY_MAX = 100         # count cap


# ─── persistence ─────────────────────────────────────────────────────────

def _rr_load():
    data = load_store(_RR_STORE, {})
    texts = data.get("texts") if isinstance(data, dict) else None
    active = data.get("active") if isinstance(data, dict) else None
    spidey = data.get("spidey") if isinstance(data, dict) else None
    out_texts = {}
    for m in _MODES:
        lst = (texts or {}).get(m) if isinstance(texts, dict) else None
        out_texts[m] = [str(t) for t in lst if str(t).strip()] if isinstance(lst, list) else list(_DEFAULT_TEXTS[m])
    out_active = {}
    if isinstance(active, dict):
        for k, v in active.items():
            if isinstance(v, dict) and v.get("mode") in _MODES:
                try:
                    out_active[int(k)] = v
                except (TypeError, ValueError):
                    continue
    out_spidey = {}
    if isinstance(spidey, dict):
        for k, v in spidey.items():
            if isinstance(v, dict) and str(v.get("text", "")).strip():
                try:
                    out_spidey[int(k)] = {"text": str(v["text"]), "count": int(v.get("count", 0))}
                except (TypeError, ValueError):
                    continue
    return out_texts, out_active, out_spidey


def register_replyraid(client):

    _texts, _active, _spidey = _rr_load()

    _sudo_cache = {"ids": set(), "ts": 0.0}

    def _sudo_ids():
        """Sudo list — 60s cache (har message par JSON read mehnga hai)."""
        now = time.time()
        if now - _sudo_cache["ts"] > 60:
            try:
                import plugins.botcontroller as _bc
                _sudo_cache["ids"] = set(_bc._sudo_ids())
            except Exception:
                d = load_store("sudo", {})
                users = d.get("users") if isinstance(d, dict) else None
                _sudo_cache["ids"] = set()
                for u in (users or []):
                    try:
                        _sudo_cache["ids"].add(int(u))
                    except (TypeError, ValueError):
                        pass
            _sudo_cache["ts"] = now
        return _sudo_cache["ids"]

    def _persist():
        save_store(_RR_STORE, {
            "texts": _texts,
            "active": {str(k): v for k, v in _active.items()},
            "spidey": {str(k): v for k, v in _spidey.items()},
        })

    # ─── target resolve (reply | uid | @username) ─────────────────────────

    async def _resolve(event, arg):
        reply = await event.get_reply_message()
        if reply and reply.sender_id:
            name = "User"
            try:
                s = await reply.get_sender()
                name = (getattr(s, "first_name", None) or getattr(s, "title", None)
                        or "User")
            except Exception:
                pass
            return int(reply.sender_id), name
        a = (arg or "").strip()
        if a:
            if a.isdigit():
                return int(a), f"`{a}`"
            try:
                ent = await client.get_entity(a)
                if getattr(ent, "id", None):
                    name = (getattr(ent, "first_name", None) or getattr(ent, "title", None)
                            or "User")
                    return int(ent.id), name
            except Exception:
                return None, "❌ Target resolve nahi hua — reply / uid / @user"
        return None, None

    async def _safe_me():
        try:
            return (await client.get_me()).id
        except Exception:
            return None

    # ─── generic arm/toggle ──────────────────────────────────────────────

    async def _arm(event, arg, mode):
        uid, info = await _resolve(event, arg)
        if uid is None:
            if info:
                return await event.edit(info)
            return await event.edit(
                f"❌ **{_MODE_TITLES[mode]}** — target do:\n"
                f"┃ reply karke `.{mode}` ya `.{_mode_cmd(mode)} <uid/@user>`")
        me = await _safe_me()
        if me and uid == me:
            return await event.edit("🙃 Khud par raid? Nice try.")
        if uid == OWNER_ID or uid in _sudo_ids():
            return await event.edit("🛡 Owner/Sudo raid-target nahi ban sakta.")
        cur = _active.get(uid)
        if cur and cur.get("mode") == mode:
            _active.pop(uid, None)
            _persist()
            return await event.edit(f"🛑 **{_MODE_TITLES[mode]}** OFF — {info}")
        _active[uid] = {"mode": mode, "name": info, "ts": time.time()}
        _persist()
        await event.edit(
            f"🔥 **{_MODE_TITLES[mode]}** ON — {info} (`{uid}`)\n"
            f"┃ band: usi par dobara · sab: `.stopraids`", link_preview=False)

    def _mode_cmd(mode):
        return {"reply": "replyraid", "flag": "flag", "hrr": "hrr",
                "god": "replygod", "frr": "frr"}[mode]

    # ─── individual stop (no-arg = us mode ke sab) ────────────────────────

    async def _disarm(event, arg, mode):
        uid, _ = await _resolve(event, arg) if (arg or event.is_reply) else (None, None)
        if uid is not None:
            cur = _active.get(uid)
            if cur and cur.get("mode") == mode:
                _active.pop(uid, None)
                _persist()
                return await event.edit(f"🛑 **{_MODE_TITLES[mode]}** OFF — {cur.get('name')}")
            return await event.edit(f"⚠️ Is user par **{_MODE_TITLES[mode]}** active nahi hai.")
        hits = [u for u, v in _active.items() if v.get("mode") == mode]
        if not hits:
            return await event.edit(f"📭 **{_MODE_TITLES[mode]}** — koi active nahi.")
        for u in hits:
            _active.pop(u, None)
        _persist()
        await event.edit(f"🛑 **{_MODE_TITLES[mode]}** — {len(hits)} band.")

    # ═══════════════════════════ COMMANDS ═══════════════════════════════

    # ── .replyraid / .rraid — toggle reply raid ──────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:replyraid|rraid)(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_replyraid(event):
        await _arm(event, event.pattern_match.group(1), "reply")

    # ── .flag — toggle flag raid ─────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.flag(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_flag(event):
        await _arm(event, event.pattern_match.group(1), "flag")

    # ── .hrr — toggle heart raid ─────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.hrr(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_hrr(event):
        await _arm(event, event.pattern_match.group(1), "hrr")

    # ── .replygod / .godraid — toggle 3x god raid ────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:replygod|godraid)(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_god(event):
        await _arm(event, event.pattern_match.group(1), "god")

    # ── .frr — toggle fun raid (reply + 🤣 react) ────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.frr(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_frr(event):
        await _arm(event, event.pattern_match.group(1), "frr")

    # ── stops ────────────────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:sreply|srraid)(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_sreply(event):
        await _disarm(event, event.pattern_match.group(1), "reply")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sflag(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_sflag(event):
        await _disarm(event, event.pattern_match.group(1), "flag")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.shrr(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_shrr(event):
        await _disarm(event, event.pattern_match.group(1), "hrr")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sgod(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_sgod(event):
        await _disarm(event, event.pattern_match.group(1), "god")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sfrr(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_sfrr(event):
        await _disarm(event, event.pattern_match.group(1), "frr")

    # ── .stopraids — SAB kuch band (modes + spidey) ──────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.stopraids\s*$"))
    @client.flood_safe
    async def _cmd_stopraids(event):
        n = len(_active) + len(_spidey)
        _active.clear()
        _spidey.clear()
        _persist()
        await event.edit(f"🛑 **ALL RAIDS OFF** — {n} cleared.")

    # ── .replyspidey / .spidey <text> <count> ────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.(?:replyspidey|spidey)\s+([\s\S]+?)\s+(\d{1,4})\s*$"))
    @client.flood_safe
    async def _cmd_spidey(event):
        text = event.pattern_match.group(1).strip()
        count = max(1, min(int(event.pattern_match.group(2)), _SPIDEY_MAX))
        reply = await event.get_reply_message()
        if not reply or not reply.sender_id:
            return await event.edit("❌ **SPIDEY** — target ko reply karke:\n"
                                    "┃ `.spidey <text> <count>`")
        uid, name = int(reply.sender_id), "User"
        try:
            s = await reply.get_sender()
            name = (getattr(s, "first_name", None) or getattr(s, "title", None) or "User")
        except Exception:
            pass
        me = await _safe_me()
        if me and uid == me:
            return await event.edit("🙃 Khud par spidey? Nahi.")
        if uid == OWNER_ID or uid in _sudo_ids():
            return await event.edit("🛡 Owner/Sudo ko skip karta hoon.")
        _spidey[uid] = {"text": text[:3500], "count": count, "name": name}
        _persist()
        await event.edit(f"☄️ **SPIDEY** ON — {name} × `{count}` messages.")

    # ── .sspidey — spidey band (reply = ek, no-arg = sab) ────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.sspidey(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_sspidey(event):
        arg = event.pattern_match.group(1)
        uid, _ = await _resolve(event, arg) if (arg or event.is_reply) else (None, None)
        if uid is not None:
            if uid in _spidey:
                _spidey.pop(uid, None)
                _persist()
                return await event.edit("🛑 **SPIDEY** OFF.")
            return await event.edit("⚠️ Is user par spidey active nahi.")
        if not _spidey:
            return await event.edit("📭 Koi spidey active nahi.")
        _spidey.clear()
        _persist()
        await event.edit("🛑 **SPIDEY** — sab band.")

    # ── .raidstatus — live picture ───────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.raidstatus\s*$"))
    @client.flood_safe
    async def _cmd_raidstatus(event):
        if not _active and not _spidey:
            return await event.edit("📭 **RAIDS** — kuch active nahi.\n"
                                    "┃ `.replyraid` `.flag` `.hrr` `.replygod` `.frr` `.spidey`")
        lines = ["✦ ━〔 🔥 ACTIVE RAIDS 〕━ ✦"]
        for mode in _MODES:
            users = [(u, v) for u, v in _active.items() if v.get("mode") == mode]
            for u, v in users:
                lines.append(f"┃ {_MODE_TITLES[mode]:<10} → {v.get('name')} (`{u}`)")
        for u, v in _spidey.items():
            lines.append(f"┃ {'SPIDEY':<10} → {v.get('name', 'User')} (`{u}`) × {v.get('count', 0)}")
        lines.append(f"✦ ━━━━ total: {len(_active) + len(_spidey)} ━━━━ ✦")
        await event.edit("\n".join(lines), link_preview=False)

    # ── .setrraid <mode> <text> — slot me text add ───────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.setrraid\s+(\S+)\s+([\s\S]+)$"))
    @client.flood_safe
    async def _cmd_setrraid(event):
        mode = event.pattern_match.group(1).lower().strip()
        text = event.pattern_match.group(2).strip()
        if mode not in _MODES:
            return await event.edit("❌ Mode: " + " / ".join(f"`{m}`" for m in _MODES))
        _texts.setdefault(mode, []).append(text[:1000])
        _persist()
        await event.edit(f"✅ **{_MODE_TITLES[mode]}** slot +1 → total `{len(_texts[mode])}` "
                         f"(`.listrraid {mode}`)")

    # ── .listrraid [mode] ────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.listrraid(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_listrraid(event):
        mode = (event.pattern_match.group(1) or "").lower().strip()
        if mode and mode not in _MODES:
            return await event.edit("❌ Mode: " + " / ".join(f"`{m}`" for m in _MODES))
        modes = [mode] if mode else list(_MODES)
        lines = ["✦ ━〔 📝 RAID TEXT SLOTS 〕━ ✦"]
        for m in modes:
            lines.append(f"\n● **{_MODE_TITLES[m]}** ({len(_texts.get(m, []))})")
            for i, t in enumerate(_texts.get(m, [])[:10], 1):
                lines.append(f"┃ {i}. {t[:60]}")
            if len(_texts.get(m, [])) > 10:
                lines.append(f"┃ … +{len(_texts[m]) - 10} more")
        lines.append("\n✦ `.setrraid <mode> <text>` add · `.clearrraid <mode>` reset ✦")
        await event.edit("\n".join(lines), link_preview=False)

    # ── .clearrraid <mode> — default par wapas ───────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.clearrraid\s+(\S+)\s*$"))
    @client.flood_safe
    async def _cmd_clearrraid(event):
        mode = event.pattern_match.group(1).lower().strip()
        if mode not in _MODES:
            return await event.edit("❌ Mode: " + " / ".join(f"`{m}`" for m in _MODES))
        _texts[mode] = list(_DEFAULT_TEXTS[mode])
        _persist()
        await event.edit(f"♻️ **{_MODE_TITLES[mode]}** → defaults reset.")

    # ═════════════════════ THE WATCHER (engine) ═════════════════════════

    @client.on(events.NewMessage(incoming=True))
    async def _rraid_watch(event):
        try:
            sid = event.sender_id
            if not sid or sid == OWNER_ID or sid in _sudo_ids():
                return
            ent = _active.get(sid)
            sp = _spidey.get(sid)
            if not ent and not sp:
                return

            # ── spidey: count-based custom text ──
            if sp and sp.get("count", 0) > 0:
                try:
                    await throttle("send")
                    await event.reply(sp["text"])
                    sp["count"] -= 1
                    if sp["count"] <= 0:
                        _spidey.pop(sid, None)
                        _persist()
                except FloodWaitError as fw:
                    note_flood(fw.seconds)
                    return
                except Exception:
                    pass

            if not ent:
                return
            mode = ent.get("mode")
            texts = _texts.get(mode) or _DEFAULT_TEXTS.get(mode) or ["⚡"]
            name = ent.get("name") or "User"
            line = random.choice(texts).replace("{name}", name)

            try:
                if mode == "god":
                    for _ in range(_GOD_BURST):
                        await throttle("send")
                        await event.reply(random.choice(texts).replace("{name}", name))
                        await safe_sleep(_GOD_GAP)
                else:
                    await throttle("send")
                    msg = await event.reply(line)
                    if mode == "frr" and msg:
                        try:
                            await client(SendReactionRequest(
                                peer=event.chat_id, msg_id=msg.id,
                                reaction=[ReactionEmoji(emoticon="🤣")]))
                        except Exception:
                            pass
            except FloodWaitError as fw:
                note_flood(fw.seconds)   # 🛡 shield khud pacing adjust karega
            except Exception:
                pass
        except Exception as e:
            log.debug("[replyraid] watcher: %s", e)


COMMANDS_REPLYRAID = {
    "description": "Reply Raids (Victor Pack)",
    "commands": [
        (".replyraid / .rraid (reply|@user|uid)", "REPLY raid TOGGLE — har message par funny reply"),
        (".flag (reply|target)", "FLAG raid TOGGLE — country-flag frames"),
        (".hrr (reply|target)", "HEART raid TOGGLE — decorative heart art"),
        (".replygod / .godraid (reply|target)", "GOD raid TOGGLE — 3x burst per message"),
        (".frr (reply|target)", "FUN raid TOGGLE — reply + 🤣 reaction"),
        (".sreply / .sflag / .shrr / .sgod / .sfrr", "individual stops (no-arg = us mode ke sab)"),
        (".replyspidey / .spidey <text> <count>", "count-based custom raid (reply target, max 100)"),
        (".sspidey [target]", "spidey band (reply = ek, no-arg = sab)"),
        (".stopraids", "SAB raids + spidey ek jhatke me band"),
        (".raidstatus", "live raid dashboard"),
        (".setrraid <mode> <text>", "mode ke text slot me nayi line add"),
        (".listrraid [mode]", "text slots dekho"),
        (".clearrraid <mode>", "mode ke slots default par reset"),
    ],
}
