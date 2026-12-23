#!/usr/bin/env python3
"""Offline test suite for core/inline_menu.py v2.0 (wallpapers + ALL colored buttons).

Run with:  python3 tests/test_inline_menu.py
"""
import asyncio
import copy
import importlib
import os
import re
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from telethon import events  # noqa: E402
from telethon.errors import BotInlineDisabledError, ChatSendInlineForbiddenError  # noqa: E402

import core  # noqa: E402
from core import command_registry  # noqa: E402
from core import inline_menu as im  # noqa: E402
from core import state as _state  # noqa: E402
from core.ui import register_builtin_commands  # noqa: E402


class FakeBuilder:
    def __init__(self):
        self.calls = []

    async def article(self, **kw):
        self.calls.append(("article", kw))
        return {"kind": "article", **kw}

    async def photo(self, **kw):
        self.calls.append(("photo", kw))
        return {"kind": "photo", **kw}

    async def document(self, **kw):
        self.calls.append(("document", kw))
        return {"kind": "document", **kw}


class FakeInlineEvent:
    def __init__(self, text: str, user_id: int):
        self.text = text
        self.query = type("Q", (), {"user_id": user_id})()
        self.sender_id = user_id
        self.builder = FakeBuilder()
        self.answered = None

    async def answer(self, results, **kw):
        self.answered = (results, kw)


class FakeCallbackEvent:
    def __init__(self, data: bytes, sender_id: int):
        self.data = data
        self.sender_id = sender_id
        self.answers = []
        self.edits = []

    async def answer(self, text="", **kw):
        self.answers.append((text, kw))

    async def edit(self, text, **kw):
        self.edits.append((text, kw))


class FakeInlineResult:
    def __init__(self, payload, clicked_log):
        self.payload = payload
        self.clicked_log = clicked_log

    async def click(self, chat_id, reply_to=None, hide_via=False):
        self.clicked_log.append((chat_id, reply_to, hide_via, self.payload))


class FakeBotClient:
    def __init__(self, username="sukuna_test_bot", uid=99999):
        self.handlers = []
        self.username = username
        self.uid = uid

    def is_connected(self):
        return True

    def on(self, ev):
        def deco(fn):
            self.handlers.append((ev, fn))
            return fn
        return deco

    async def get_me(self):
        return type("BotMe", (), {"id": self.uid, "username": self.username, "first_name": "SukunaMenu"})()


class FakeUserClient:
    def __init__(self, bot_client=None, mode="ok"):
        self.handlers = []
        self.bot_client = bot_client
        self.mode = mode
        self.clicked = []
        self.queries = []
        self.stop_processes = {}
        self.flood_safe = lambda f: f
        self.session = type("S", (), {"dc_id": 2})()

    def on(self, ev):
        def deco(fn):
            self.handlers.append((ev, fn))
            return fn
        return deco

    def add_event_handler(self, fn, ev):
        self.handlers.append((ev, fn))

    async def get_me(self):
        return type("Me", (), {"id": 424242, "first_name": "Sukuna", "username": "sukuna_owner"})()

    async def send_message(self, *a, **k):
        return type("M", (), {"id": 1})()

    async def send_file(self, *a, **k):
        return type("M", (), {"id": 1})()

    async def inline_query(self, bot_username, query):
        self.queries.append((bot_username, query))
        if self.mode == "disabled":
            raise BotInlineDisabledError(request=None)
        if self.mode == "forbidden":
            raise ChatSendInlineForbiddenError(request=None)
        if self.mode == "pic_fail" and query == "menu":
            raise RuntimeError("WEBPAGE_CURL_FAILED")
        ev = FakeInlineEvent(query, _state.OWNER_ID)
        for event_obj, fn in self.bot_client.handlers:
            if isinstance(event_obj, events.InlineQuery):
                await fn(ev)
        results, _kw = ev.answered
        return [FakeInlineResult(r, self.clicked) for r in results]


class FakeMsgEvent:
    def __init__(self, text, chat_id=777, reply_to=None):
        self.text = text
        self.chat_id = chat_id
        self.reply_to_msg_id = reply_to
        self.pattern_match = None
        self.edits = []
        self.deleted = False

    async def edit(self, text, **kw):
        self.edits.append((text, kw))
        return self

    async def delete(self):
        self.deleted = True


def _load_all_plugins(client):
    command_registry.clear()
    pdir = os.path.join(BASE, "plugins")
    for name in sorted(f[:-3] for f in os.listdir(pdir) if f.endswith(".py") and not f.startswith("_")):
        mod = importlib.import_module(f"plugins.{name}")
        reg = meta = None
        for attr in sorted(dir(mod)):
            obj = getattr(mod, attr)
            if reg is None and attr.startswith("register") and callable(obj):
                reg = obj
            if meta is None and attr.startswith("COMMANDS") and isinstance(obj, dict):
                meta = obj
        if reg:
            reg(client)
        command_registry[name] = meta or {"description": name, "commands": []}


def _check_buttons(rows, label, require_colored=False):
    assert rows, f"{label}: buttons empty"
    for r_i, row in enumerate(rows):
        assert row, f"{label}: row {r_i} empty"
        for btn in row:
            raw = getattr(btn, "button", btn)
            data = getattr(raw, "data", None)
            if data is not None:
                assert len(data) <= im.CB_MAX_BYTES, f"{label}: callback_data > 64 bytes: {data!r}"
            if require_colored and im._HAS_BTN_STYLE:
                st = getattr(raw, "style", None)
                has_color = bool(st and (st.bg_primary or st.bg_success or st.bg_danger))
                assert has_color, f"{label}: button {getattr(raw, 'text', '?')!r} missing color style!"


async def run_cmd(client, text):
    for ev, fn in client.handlers:
        if not isinstance(ev, events.NewMessage):
            continue
        pat = getattr(ev, "pattern", None)
        if not pat:
            continue
        m = pat(text) if callable(pat) else re.match(pat, text)
        if m:
            e = FakeMsgEvent(text)
            e.pattern_match = m
            await fn(e)
            return e
    raise AssertionError(f"No handler matched {text!r}")


async def main():
    tmp = tempfile.mkdtemp(prefix="sukuna_menu_test_")
    orig_data_dir, orig_custom_dir = im.DATA_DIR, im.CUSTOM_WALL_DIR
    orig_load, orig_save = im.load_store, im.save_store
    mem_store = {}
    im.DATA_DIR = tmp
    im.CUSTOM_WALL_DIR = os.path.join(tmp, "menu_wallpapers")
    im.load_store = lambda name, default=None: copy.deepcopy(mem_store.get(name, {} if default is None else default))
    im.save_store = lambda name, data: (mem_store.__setitem__(name, copy.deepcopy(data)) or True)
    im._PHOTO_CACHE.clear()

    try:
        bot = FakeBotClient()
        user = FakeUserClient(bot_client=bot)
        _state.OWNER_ID = 424242
        register_builtin_commands(user)
        _load_all_plugins(user)

        # 1) Default 4 wallpapers exist and rotate cleanly
        pool = im.list_wallpapers()
        assert len(pool) == 4, f"Expected 4 default wallpapers, got {len(pool)}"
        seen = []
        for _ in range(5):
            e, idx, tot = im.select_wallpaper(advance=True)
            assert e and tot == 4
            seen.append(idx)
        assert seen == [1, 2, 3, 0, 1], f"Unexpected NEXT rotation: {seen}"
        # random never repeats back-to-back when >1
        cfg = im.menu_cfg_load()
        cfg["wall_mode"] = "random"
        im.menu_cfg_save(cfg)
        prev = im.menu_cfg_load()["wall_idx"]
        for _ in range(8):
            _, cur, _ = im.select_wallpaper(advance=True)
            assert cur != prev
            prev = cur
        # fixed stays locked
        cfg = im.menu_cfg_load()
        cfg.update(wall_mode="fixed", wall_fixed=2)
        im.menu_cfg_save(cfg)
        for _ in range(3):
            _, cur, _ = im.select_wallpaper(advance=True)
            assert cur == 2
        # off returns None
        cfg = im.menu_cfg_load()
        cfg["wall_mode"] = "off"
        im.menu_cfg_save(cfg)
        assert im.select_wallpaper(advance=True)[0] is None
        im.menu_cfg_save(dict(im.DEFAULT_CFG))
        print("✓ Wallpaper engine: 4 HD defaults + NEXT/RANDOM/FIXED/OFF rotation passed")

        # 2) ALL buttons colored across vivid/crimson/neon + all 3 themes + all caption modes
        for cm in ("vivid", "crimson", "neon", "classic"):
            req_col = (cm != "classic")
            for theme_name in im.THEMES:
                for cap_mode in im.CAPTION_MODES:
                    cfg = dict(im.DEFAULT_CFG, theme=theme_name, color_mode=cm, caption_mode=cap_mode)
                    for is_photo in (False, True):
                        lim = im.PHOTO_CAPTION_LIMIT if is_photo else im.TEXT_MESSAGE_LIMIT
                        t, b = im.build_home_view(cfg, is_photo=is_photo)
                        assert len(t) <= lim
                        _check_buttons(b, f"home:{cm}:{theme_name}:{cap_mode}", require_colored=req_col)

        for cm in ("vivid", "crimson", "neon"):
            cfg = dict(im.DEFAULT_CFG, color_mode=cm)
            for label, (t, b) in [
                ("cat", im.build_category_view("ai_media", 0, cfg, is_photo=True)),
                ("all", im.build_all_modules_view(0, cfg, is_photo=True)),
                ("mod", im.build_module_view(0, 0, "special", 0, cfg, is_photo=True)),
                ("stats", im.build_stats_view(cfg, is_photo=True)),
                ("tasks", im.build_tasks_view(cfg, is_photo=True)),
                ("wall", im.build_wallpaper_view(cfg, is_photo=True)),
                ("theme", im.build_theme_view(cfg, is_photo=True)),
                ("closed", im.build_closed_view(cfg)),
            ]:
                assert len(t) <= im.PHOTO_CAPTION_LIMIT or label == "closed"
                _check_buttons(b, f"{label}:{cm}", require_colored=True)
        print(f"✓ ALL-colored buttons verified across vivid/crimson/neon (btn_style={im._HAS_BTN_STYLE})")

        # 3) Attach bot & test inline photo launch + clean caption
        im._attach_bot_handlers(bot)
        im._MENU_BOT_CLIENT = bot
        im._MENU_BOT_META.update(username=bot.username, id=bot.uid, source="dedicated", is_dedicated=False)
        ev = await run_cmd(user, ".menu")
        assert ev.deleted is True and len(user.clicked) == 1
        chat_id, _rt, hide_via, payload = user.clicked[0]
        assert chat_id == 777 and hide_via is True
        assert payload["kind"] == "photo", f"Expected photo inline card, got {payload['kind']!r}"
        assert "╔" not in payload["text"], "Default clean caption should NOT contain bulky ASCII box!"
        assert "SUKUNA-X DOMAIN" in payload["text"]
        print("✓ Inline .menu launches as HD photo wallpaper with clean luxury caption & hide_via=True")

        # 4) Callback navigation including Wallpaper Studio + Color Mode Studio
        cb_fn = [fn for e, fn in bot.handlers if isinstance(e, events.CallbackQuery)][0]
        stranger = FakeCallbackEvent(b"sm:h", sender_id=111)
        await cb_fn(stranger)
        assert stranger.edits == [] and stranger.answers[0][1].get("alert") is True

        for data_b, expect_sub in [
            (b"sm:w", "WALLPAPER STUDIO"),
            (b"sm:wn", "WALLPAPER STUDIO"),
            (b"sm:wp", "WALLPAPER STUDIO"),
            (b"sm:wr", "WALLPAPER STUDIO"),
            (b"sm:wm", "RANDOM"),
            (b"sm:wc", "TITLE"),
            (b"sm:wl", "FIXED"),
            (b"sm:th", "THEME STUDIO"),
            (b"sm:cm:crimson", "CRIMSON"),
            (b"sm:ts:cyber", "CYBER"),
            (b"sm:tl:5:3", "5 × 3"),
            (b"sm:tc", "OFF"),
            (b"sm:c:ai_media:0", "AI &amp; MEDIA"),
            (b"sm:m:0:0:special:0", "SUKUNA"),
            (b"sm:a:0", "ALL MODULES"),
            (b"sm:s", "LIVE DASHBOARD"),
            (b"sm:t", "ACTIVE TASKS"),
            (b"sm:x", "Tap below to open anytime"),
            (b"sm:h", "SUKUNA-X DOMAIN"),
        ]:
            cbe = FakeCallbackEvent(data_b, sender_id=424242)
            await cb_fn(cbe)
            assert cbe.edits and expect_sub.lower() in cbe.edits[0][0].lower(), (
                f"Expected {expect_sub!r} for {data_b!r}, got {cbe.edits[0][0][:120]!r}"
            )
        # Verify media swap happened on next/prev/random
        wn_ev = FakeCallbackEvent(b"sm:wn", sender_id=424242)
        await cb_fn(wn_ev)
        assert "file" in wn_ev.edits[0][1], "Expected live wallpaper file swap on sm:wn!"
        print("✓ Callback flow: Wallpaper Studio live swap, Color Studio, lock, caption cycle & owner-lock passed")

        # 5) Error recovery (forbidden + photo fail retry -> article)
        user.mode = "forbidden"
        e_f = await run_cmd(user, ".menu")
        assert e_f.edits and "restricted" in e_f.edits[0][0].lower()

        user.mode = "pic_fail"
        user.clicked.clear()
        e_p = await run_cmd(user, ".menu")
        assert e_p.deleted is True and ("sukuna_test_bot", "menu:nopic") in user.queries
        print("✓ Error recovery: forbidden fallback + nopic retry passed")

        # 6) CLI commands: .menuwall, .menucolor, .menucap, .menubot, .menustyle, .menulayout, .menutitle + v7.14 Privacy/Brand Studio
        im.menu_cfg_save(copy.deepcopy(im.DEFAULT_CFG))
        assert "MENU WALLPAPERS" in (await run_cmd(user, ".menuwall")).edits[0][0]
        assert "FIXED" in (await run_cmd(user, ".menuwall mode fixed")).edits[0][0]
        assert "Locked" in (await run_cmd(user, ".menuwall set 2")).edits[0][0]
        assert "TITLE" in (await run_cmd(user, ".menuwall caption title")).edits[0][0]
        assert "Deleted" in (await run_cmd(user, ".menuwall del 1")).edits[0][0]
        assert len(im.list_wallpapers()) == 3
        assert "restored" in (await run_cmd(user, ".menuwall reset")).edits[0][0]
        assert len(im.list_wallpapers()) == 4
        assert "CRIMSON" in (await run_cmd(user, ".menucolor crimson")).edits[0][0]
        assert "FULL" in (await run_cmd(user, ".menucap full")).edits[0][0]
        assert "INLINE MENU BOT STATUS" in (await run_cmd(user, ".menubot")).edits[0][0]
        assert "ROYAL" in (await run_cmd(user, ".menustyle royal")).edits[0][0]
        assert "4 × 2" in (await run_cmd(user, ".menulayout 4 2")).edits[0][0]
        assert "MY DOMAIN" in (await run_cmd(user, ".menutitle MY DOMAIN")).edits[0][0]
        assert "DARK LORD" in (await run_cmd(user, ".menuname DARK LORD")).edits[0][0]
        assert im.brand_name() == "DARK LORD"
        assert "HIDDEN" in (await run_cmd(user, ".menuname hide")).edits[0][0]
        assert im.brand_name() == ""
        assert "HIDDEN" in (await run_cmd(user, ".menuver off")).edits[0][0]
        assert im.brand_version() == ""
        assert "⚡" in (await run_cmd(user, ".menuicon ⚡")).edits[0][0]
        assert "Private Panel" in (await run_cmd(user, ".menusub Private Panel")).edits[0][0]
        assert "Hidden" in (await run_cmd(user, ".menuhide owner mods cmds")).edits[0][0]
        assert "Shown" in (await run_cmd(user, ".menushow owner")).edits[0][0]
        assert "PRIVACY & BRANDING STATUS" in (await run_cmd(user, ".menuprivacy")).edits[0][0]
        # Presets + stealth empty caption check
        assert "STEALTH" in (await run_cmd(user, ".menupreset stealth")).edits[0][0]
        t_st, b_st = im.build_home_view(is_photo=True)
        assert t_st == "", f"Expected empty caption in stealth photo mode, got: {t_st!r}"
        _check_buttons(b_st, "stealth", require_colored=True)
        # Global propagation to core/ui.py (.help / .alive / .stats) when name + ver hidden!
        import core.ui as _ui
        htxt = _ui._render_home_text(1)
        assert "SUKUNA-X DOMAIN" not in htxt and "v7.14" not in htxt, f"Hidden brand leaked in .help: {htxt[:180]}"
        al_ev = await run_cmd(user, ".alive")
        assert "SUKUNA-X" not in al_ev.edits[-1][0] and "v7.14" not in al_ev.edits[-1][0], f"Leaked in .alive: {al_ev.edits[-1][0]}"
        st_ev = await run_cmd(user, ".stats")
        assert "SUKUNA-X" not in st_ev.edits[-1][0] and "v7.14" not in st_ev.edits[-1][0], f"Leaked in .stats: {st_ev.edits[-1][0]}"
        # Callback Privacy Studio live toggles & presets
        for data_b, expect_sub in [
            (b"sm:p", "PRIVACY &amp; BRAND"),
            (b"sm:pv:name", "PRIVACY &amp; BRAND"),
            (b"sm:pv:ver", "PRIVACY &amp; BRAND"),
            (b"sm:pr:minimal", "DARK LORD"),
            (b"sm:pr:stealth", ""),
            (b"sm:pr:normal", "DARK LORD"),
        ]:
            cbe = FakeCallbackEvent(data_b, sender_id=424242)
            await cb_fn(cbe)
            assert cbe.edits, f"No edit for {data_b!r}"
            if expect_sub:
                assert expect_sub.lower() in cbe.edits[0][0].lower(), f"{data_b!r} got {cbe.edits[0][0]!r}"
            else:
                assert cbe.edits[0][0] == "", f"Expected empty text for stealth, got {cbe.edits[0][0]!r}"
        # Custom name + hidden version in .help + .version
        await run_cmd(user, ".menupreset normal")
        await run_cmd(user, ".menuname PHANTOM KING")
        await run_cmd(user, ".menuver off")
        assert "PHANTOM KING" in _ui._render_home_text(1)
        assert "v7.14" not in _ui._render_home_text(1)
        import plugins.maintenance as _maint
        _v_client = FakeUserClient()
        _maint.register_maintenance(_v_client)
        vev = await run_cmd(_v_client, ".version")
        assert "PHANTOM KING" in vev.edits[-1][0] and "Hidden" in vev.edits[-1][0], f"Got: {vev.edits}"
        print("✓ v7.14 Privacy/Brand Studio: .menuname, .menuver, .menuicon, .menusub, .menuhide/show, stealth empty caption & global .help/.alive/.stats/.version sync passed")

        # 7) Preview rendered clean home card + color map
        im.menu_cfg_save(copy.deepcopy(im.DEFAULT_CFG))
        t, b = im.build_home_view(is_photo=True)
        assert "#1/4" in t, f"Expected #1/4 after reset, got: {t}"
        print("\n── v2.0 CLEAN WALLPAPER HOME CARD ──")
        print(t)
        print("\nButtons (with colors):")
        for r in b:
            cells = []
            for x in r:
                raw = getattr(x, "button", x)
                st = getattr(raw, "style", None)
                tag = "R" if (st and st.bg_danger) else ("G" if (st and st.bg_success) else ("B" if (st and st.bg_primary) else "-"))
                cells.append(f"[{tag}: {raw.text}]")
            print("  " + " | ".join(cells))
        print("\nALL v2.0 INLINE MENU TESTS PASSED ✅")
    finally:
        im.DATA_DIR = orig_data_dir
        im.CUSTOM_WALL_DIR = orig_custom_dir
        im.load_store, im.save_store = orig_load, orig_save
        im._MENU_BOT_CLIENT = None
        im._PHOTO_CACHE.clear()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
