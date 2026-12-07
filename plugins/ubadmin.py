# ── SUKUNA-X DOMAIN plugin ─────────────────────────────────────────────
from core import *  # noqa: F401,F403 — shared engine (events, throttle, load_store/save_store …)

# ============================================================================
#  SECTION: UBADMIN — SUDO/admin manager + group lock (v7.13 VICTOR PACK)
#  Standalone Victor userbot (fun.py) ke addadmin/deladmin/admins + lock/
#  unlock + purge + throw + addbots ka Sukuna-style port.
#
#  IMPORTANT — ye repo me pehle se maujood cheezon ke saath integrate hai:
#    • "admins" yahan SUDO USERS hain → data/sudo.json me save hote hain
#      (wahi store jo BotController ke .addsudo/.listsudo use karte hain)
#      → matlab: .addadmin se add kiya toh .listsudo me bhi dikhega, aur
#        BotController commands bhi wo user chala sakta hai. EK source of truth.
#    • .admins (repo) pehle se group-admins dikhata hai → isliye list
#      command ka naam .uadmins hai (userbot admins).
#    • .lock/.unlock (admin.py) pehle se group-permissions lock karte hain
#      → isliye message-lock yahan .glock/.gunlock hai.
#    • .purge/.kick (admin.py) already hain → aliases hi rakhe hain.
#
#  Commands:
#    .addadmin (reply|uid|@user) → sudo user add (bot-controlled access)
#    .deladmin (reply|uid|@user) → sudo user remove
#    .uadmins                   → userbot admins/sudos list
#    .glock / .gunlock          → group message-lock (non-admin delete)
#    .addbots <n>               → bots add karo group me (list config me)
# ============================================================================

from telethon.tl.functions.channels import InviteToChannelRequest
from telethon.tl.functions.messages import AddChatUserRequest
from telethon.tl.types import Chat as _TChat

_UBA_STORE = "sudo"                 # data/sudo.json — BotController wala hi

# Bot usernames jo .addbots se add hote hain (apne bots yahan daalo)
ADD_BOTS_LIST = [
    # "YourHelperBot",        # ← apna bot username likho (bina @)
]

_GLOCK_STORE = "glock"              # data/glock.json — locked chat ids


def register_ubadmin(client):

    _glock = load_store(_GLOCK_STORE, {})
    if not isinstance(_glock, dict):
        _glock = {}
    _glock.setdefault("chats", {})   # { "chat_id": ts }

    def _persist_glock():
        save_store(_GLOCK_STORE, _glock)

    def _sudo_ids():
        try:
            import plugins.botcontroller as _bc
            return set(_bc._sudo_ids())
        except Exception:
            d = load_store(_UBA_STORE, {})
            users = d.get("users") if isinstance(d, dict) else None
            ids = set()
            for u in (users or []):
                try:
                    ids.add(int(u))
                except (TypeError, ValueError):
                    pass
            return ids

    def _sudo_save(ids):
        try:
            import plugins.botcontroller as _bc
            _bc._sudo_save(sorted({int(u) for u in ids if u}))
            return True
        except Exception:
            return save_store(_UBA_STORE, {"users": sorted({int(u) for u in ids if u})})

    async def _resolve(event, arg):
        """reply → uid, ya uid/@user.  Returns (uid, name) ya (None, err)."""
        reply = await event.get_reply_message()
        if reply and reply.sender_id:
            name = "User"
            try:
                s = await reply.get_sender()
                name = (getattr(s, "first_name", None) or getattr(s, "title", None) or "User")
            except Exception:
                pass
            return int(reply.sender_id), name
        a = (arg or "").strip().lstrip("@")
        if a:
            if a.isdigit():
                return int(a), f"`{a}`"
            try:
                ent = await client.get_entity(a)
                if getattr(ent, "id", None):
                    name = (getattr(ent, "first_name", None) or getattr(ent, "title", None) or "User")
                    return int(ent.id), name
            except Exception:
                pass
        return None, "❌ Reply karo ya uid/@user do"

    # ── .addadmin — sudo add (BotController sync) ────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.addadmin(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_addadmin(event):
        uid, info = await _resolve(event, event.pattern_match.group(1))
        if uid is None:
            return await event.edit(info)
        if uid == OWNER_ID:
            return await event.edit("👑 Owner already full-access hai.")
        me = None
        try:
            me = (await client.get_me()).id
        except Exception:
            pass
        if me and uid == me:
            return await event.edit("🙃 Ye toh main hi hoon.")
        ids = _sudo_ids()
        if uid in ids:
            return await event.edit(f"⚠️ {info} (`{uid}`) pehle se admin hai.")
        ids.add(uid)
        if _sudo_save(ids):
            await event.edit(f"✅ **ADMIN ADDED** — {info} (`{uid}`)\n"
                             f"┃ ab ye BotController commands bhi chala sakta hai")
        else:
            await event.edit("❌ Save fail — data/sudo.json dekho.")

    # ── .deladmin — sudo remove ──────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.deladmin(?:\s+(\S+))?\s*$"))
    @client.flood_safe
    async def _cmd_deladmin(event):
        uid, info = await _resolve(event, event.pattern_match.group(1))
        if uid is None:
            return await event.edit(info)
        if uid == OWNER_ID:
            return await event.edit("👑 Owner ko remove nahi kar sakte.")
        ids = _sudo_ids()
        if uid not in ids:
            return await event.edit(f"⚠️ {info} (`{uid}`) admin list me nahi hai.")
        ids.discard(uid)
        if _sudo_save(ids):
            await event.edit(f"🗑️ **ADMIN REMOVED** — {info} (`{uid}`)")
        else:
            await event.edit("❌ Save fail — data/sudo.json dekho.")

    # ── .uadmins — list ──────────────────────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.uadmins\s*$"))
    @client.flood_safe
    async def _cmd_uadmins(event):
        ids = sorted(_sudo_ids())
        lines = [f"✦ ━〔 👑 USERBOT ADMINS 〕━ ✦", f"┃ 👑 Owner → `{OWNER_ID}`"]
        if ids:
            for u in ids:
                lines.append(f"┃ 🛡 `{u}`")
        else:
            lines.append("┃ 📭 Koi extra admin nahi")
        lines.append(f"✦ total: {len(ids) + (1 if OWNER_ID else 0)} · add: `.addadmin` ✦")
        await event.edit("\n".join(lines), link_preview=False)

    # ── .glock / .gunlock — message lock (non-admin auto-delete) ─────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.glock\s*$"))
    @client.flood_safe
    async def _cmd_glock(event):
        if not event.is_group:
            return await event.edit("⚠️ Group only.")
        _glock["chats"][str(event.chat_id)] = time.time()
        _persist_glock()
        await event.edit("🔒 **GLOCK ON** — is chat me non-admin messages auto-delete.\n"
                         "┃ unlock: `.gunlock`")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.gunlock\s*$"))
    @client.flood_safe
    async def _cmd_gunlock(event):
        if _glock["chats"].pop(str(event.chat_id), None):
            _persist_glock()
            await event.edit("🔓 **GLOCK OFF** — sab normal.")
        else:
            await event.edit("📭 Is chat me glock on nahi tha.")

    @client.on(events.NewMessage(incoming=True))
    async def _glock_watch(event):
        """Locked chat me non-admin/non-sudo incoming → delete."""
        try:
            chat = event.chat_id
            if str(chat) not in _glock["chats"]:
                return
            sid = event.sender_id
            if not sid or sid == OWNER_ID or sid in _sudo_ids():
                return
            # group-admin hai toh rehne do
            try:
                if event.is_group:
                    perms = await client.get_permissions(chat, sid)
                    if perms and perms.is_admin:
                        return
            except Exception:
                pass
            try:
                await event.delete()
            except Exception:
                pass
        except Exception as e:
            log.debug("[glock] watcher: %s", e)

    # ── .addbots <n> — bots group me add ─────────────────────────────────
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.addbots(?:\s+(\d+))?\s*$"))
    @client.flood_safe
    async def _cmd_addbots(event):
        if not ADD_BOTS_LIST:
            return await event.edit(
                "⚠️ **ADDBOTS** — plugins/ubadmin.py ke `ADD_BOTS_LIST` me apne\n"
                "┃ bot usernames daalo (bina @), phir `.addbots <n>`")
        try:
            limit = min(max(int(event.pattern_match.group(1) or len(ADD_BOTS_LIST)), 1),
                        len(ADD_BOTS_LIST))
        except (TypeError, ValueError):
            limit = len(ADD_BOTS_LIST)
        if not event.is_group:
            return await event.edit("⚠️ Group only.")
        try:
            perms = await client.get_permissions(event.chat_id, "me")
            if not perms or not perms.is_admin:
                return await event.edit("⚠️ Mujhe is group me ADMIN hona chahiye.")
        except Exception:
            return await event.edit("❌ Permissions check fail.")
        status = await event.edit(f"🔄 Adding bots `0/{limit}`…")
        added = already = failed = 0
        chat = await event.get_chat()
        for idx, bu in enumerate(ADD_BOTS_LIST[:limit], 1):
            try:
                await status.edit(f"🔄 `{idx}/{limit}` @{bu}")
            except Exception:
                pass
            try:
                ent = await client.get_entity(bu)
                if isinstance(chat, _TChat):
                    await client(AddChatUserRequest(chat_id=chat.id, user_id=ent, fwd_limit=0))
                else:
                    await client(InviteToChannelRequest(channel=event.chat_id, users=[ent]))
                added += 1
            except FloodWaitError as fw:
                note_flood(fw.seconds)
                await asyncio.sleep(fw.seconds + 1)
            except Exception as e:
                if any(x in str(e).lower() for x in ("already", "participant", "member")):
                    already += 1
                else:
                    failed += 1
            await safe_sleep(1.0)
        try:
            await status.edit(f"📊 **ADDBOTS done** — ✅`{added}` ⚠️`{already}` ❌`{failed}`")
        except Exception:
            pass


COMMANDS_UBADMIN = {
    "description": "Userbot Admins + Group Lock (Victor Pack)",
    "commands": [
        (".addadmin (reply|uid|@user)", "userbot admin (SUDO) add — BotController se synced"),
        (".deladmin (reply|uid|@user)", "admin remove"),
        (".uadmins", "owner + admins list (.admins = group admins)"),
        (".glock / .gunlock", "group message-lock — non-admin messages auto-delete"),
        (".addbots <n>", "ADD_BOTS_LIST wale bots group me add karo"),
    ],
}
