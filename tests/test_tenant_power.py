"""IBIGS F7: start / stop / restart lobbies from the customer console (through the `oni` wrapper's commands)."""
import asyncio
import json
import os
import stat

from oni_rcon.app import Confirm, Form
from oni_rcon.config import Server
from oni_rcon.demo import serve_fakes
from oni_rcon.tenant import Notice, PowerPanel, TenantApp

LOBS = [{"service": "h3-01", "name": "IBIGS Halo 3 Server 1", "running": True, "players": ["Alice"], "max": 16},
        {"service": "h3-02", "name": "IBIGS Halo 3 Server 2", "running": True, "players": [], "max": 16},
        {"service": "h3-03", "name": "IBIGS Halo 3 Server 3", "running": False, "players": [], "max": 16}]


def fake_tool(tmp_path):
    log = tmp_path / "calls.log"
    tool = tmp_path / "oni"
    tool.write_text("#!/bin/sh\n"
                    f"echo \"$@\" >> {log}\n"
                    f"case \"$1\" in status) echo '{json.dumps(LOBS)}' ;; *) echo '   Stopping h3-01... done.' ;; esac\n")
    tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    return tool, log


async def wait_for(pilot, cond, n=100):
    for _ in range(n):
        await pilot.pause(0.05)
        if cond():
            return True
    return False


def test_f7_stop_one_with_players_needs_two_confirmations(tmp_path, monkeypatch):
    tool, log = fake_tool(tmp_path)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(160, 48)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            assert app.query_one("#power-btn")  # the sidebar button is there too
            app.screen.query_one("#power-target").value = "h3-01"
            await pilot.pause()
            await pilot.click("#stop")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            body = str(app.screen.b)
            assert "Alice" in body and "DISCONNECTED" in body and "h3-02" not in body
            assert app.screen.focused.id == "no"  # the safe choice is the default
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm) and "PLAYERS ARE ONLINE" in app.screen.t)
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: log.exists() and "stop" in log.read_text())
        calls = [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))]
        assert calls == ["status --json", "stop h3-01 --yes --force"]

    asyncio.run(go())


def test_f7_abort_changes_nothing_and_stop_all_skips_stopped(tmp_path, monkeypatch):
    tool, log = fake_tool(tmp_path)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(160, 48)) as pilot:
            await pilot.click("#power-btn")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            await pilot.click("#stop")  # ALL is the default target
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            assert "h3-03" not in str(app.screen.b)  # already stopped: not listed
            await pilot.click("#no")
            await pilot.pause(0.3)
        assert [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))] == ["status --json"]

    asyncio.run(go())


def test_empty_lobby_rechecks_players_without_force(tmp_path, monkeypatch):
    """A player joining after the dialog snapshot must not be forcibly disconnected."""
    tool, log = fake_tool(tmp_path)
    tool.write_text(tool.read_text().replace("*) echo '   Stopping h3-01... done.'", "*) echo 'players may be online'; exit 4"))
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        notices = []
        async with app.run_test(size=(80, 32)) as pilot:
            original_notify = app.notify
            def notify(message, *args, **kwargs):
                notices.append(str(message))
                original_notify(message, *args, **kwargs)
            monkeypatch.setattr(app, 'notify', notify)
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            app.screen.query_one("#power-target").value = "h3-02"
            await pilot.pause()
            await pilot.click("#restart")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: any('occupancy changed' in n for n in notices))
        assert [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))] == ["status --json", "restart h3-02 --yes"]
        assert any('Nothing was stopped' in n and 'Open F7 again' in n for n in notices)

    asyncio.run(go())


def test_f7_buttons_fit_80_columns_and_large_lobby_list(tmp_path, monkeypatch):
    tool, log = fake_tool(tmp_path)
    many = [dict(LOBS[1], service=f'h3-{i:02}', name='A long lobby name ' * 6) for i in range(1, 25)]
    tool.write_text(tool.read_text().replace(json.dumps(LOBS), json.dumps(many)))
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(80, 32)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            await pilot.pause()
            panel = app.screen.query_one('.power')
            assert 0 <= panel.region.x < panel.region.right <= 80
            for button_id in ('no', 'start', 'restart', 'stop', 'add', 'remove'):
                button = app.screen.query_one('#' + button_id)
                assert button.region.width >= len(str(button.label))
                assert 0 <= button.region.x < button.region.right <= 80
                assert 0 <= button.region.y < button.region.bottom <= 32
            assert await pilot.click('#no')
        assert [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))] == ['status --json']

    asyncio.run(go())


def test_f7_number_and_letter_keys_pick_and_act(tmp_path, monkeypatch):
    """0-9 pick the lobby (0 = all), S / R / X press START / RESTART / STOP: no counting Tab presses."""
    tool, log = fake_tool(tmp_path)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(120, 32)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            sel = app.screen.query_one("#power-target")
            await pilot.press("3")
            assert sel.value == "h3-03"
            await pilot.press("9")              # no such lobby: unchanged
            assert sel.value == "h3-03"
            await pilot.press("0")
            assert sel.value == "*"
            await pilot.press("2")
            await pilot.press("x")              # STOP h3-02: nobody on it, one confirmation
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            assert "h3-02" in str(app.screen.b) and "h3-01" not in str(app.screen.b)
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: log.exists() and "stop" in log.read_text())
        assert [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))][-1].startswith("stop h3-02")

    asyncio.run(go())


def test_confirm_arrow_keys_move_between_buttons():
    """The confirm box says "← → choose": the arrows really move between ABORT and the action."""
    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(120, 32)) as pilot:
            app.push_screen(Confirm("CONFIRM STOP", "STOP 1 server(s)", "STOP"))
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            assert app.screen.focused.id == "no"
            await pilot.press("right")
            assert app.screen.focused.id == "yes"
            await pilot.press("left")
            assert app.screen.focused.id == "no"
    asyncio.run(go())


# ---- ADD LOBBY (0.9.0+ibigs.36) ------------------------------------------------------------------------------
READY = {"state": "ready", "lobby": "h3-04", "name": "IBIGS Halo 3 Server 4", "port": 20007,
         "address": "203.0.113.7:20007", "players": 16, "left_after": 2, "have": 3, "limit": 6,
         "text": "A new lobby, h3-04, for up to 16 players. Players join it at 203.0.113.7:20007. "
                 "Your plan then has room for 2 more."}
FULL = {"state": "refused", "reason": "limit", "have": 2, "limit": 2,
        "text": "Your plan runs up to 2 lobbies and you have 2. To add one, remove a lobby you don't use "
                "(F7 → REMOVE LOBBY), or upgrade your plan."}


def add_tool(tmp_path, check, added=None):
    """A pretend `oni`: status lists LOBS (+ the new lobby once added), `add --check` answers `check`."""
    log, marker = tmp_path / "calls.log", tmp_path / "added"
    tool = tmp_path / "oni"
    new = dict(LOBS[1], service="h3-04", name="Desert Bus", running=False)
    tool.write_text(
        "#!/usr/bin/env python3\nimport json, os, sys\n"
        f"open({str(log)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        f"lobs = {LOBS!r}\n"
        f"if os.path.exists({str(marker)!r}): lobs = lobs + [{new!r}]\n"
        "a = sys.argv[1:]\n"
        "if a[:1] == ['status']: print(json.dumps(lobs))\n"
        "elif a[:1] == ['restore']: print('[]')\n"
        f"elif a[:2] == ['add', '--check']: print(json.dumps({check!r}))\n"
        f"elif a[:1] == ['add']: open({str(marker)!r}, 'w').write('x'); print(json.dumps({added!r}))\n"
        "else: print('[]')\n")
    tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    return tool, log


def calls_of(log):
    return [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))]


def test_f7_add_lobby_button_key_and_hint(tmp_path, monkeypatch):
    tool, log = add_tool(tmp_path, FULL)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            button = app.screen.query_one("#add")
            assert str(button.label) == "ADD LOBBY  A" and button.variant == "success"
            assert "A add" in str(app.screen.query_one(".dialog-keys").render())
            await pilot.press("a")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Notice))
            assert "NOT POSSIBLE" in app.screen.t
            body = app.screen.body
            assert "Your plan runs up to 2 lobbies" in body and "REMOVE LOBBY" in body and "upgrade" in body
            for internal in ("compose", "dedicated.toml", "--json", "oni add"):
                assert internal not in body
            await pilot.press("escape")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))  # back on F7
            await pilot.press("escape")
            await pilot.pause(0.2)
        assert calls_of(log) == ["status --json", "add --check --json", "status --json"]  # nothing was added

    asyncio.run(go())


def test_f7_add_lobby_names_confirms_adds_and_shows_it_selected(tmp_path, monkeypatch):
    added = {"state": "added", "lobby": "h3-04", "name": "Desert Bus", "port": 20007, "address": "203.0.113.7:20007",
             "started": False, "healthy": False, "left_after": 2,
             "text": "h3-04 added. It can start once Halo 3 is installed on the server (type setup), then F7 → START."}
    tool, log = add_tool(tmp_path, READY, added)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            await pilot.click("#add")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Form))
            assert "203.0.113.7:20007" in app.screen.note and "room for 2 more" in app.screen.note
            field = app.screen.query_one("#field-name")
            assert field.value == "IBIGS Halo 3 Server 4"   # the default, ready to change
            field.value = "-=Desert Bus=-"
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            assert "203.0.113.7:20007" in app.screen.b and "no bans, stats or admins" in app.screen.b
            assert app.screen.focused.id == "no"
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Notice))  # not started: says why
            assert "setup" in app.screen.body
            await pilot.press("enter")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            assert app.screen.query_one("#power-target").value == "h3-04"
            note = str(app.screen.query_one("#power-note").render())
            assert "h3-04" in note and "203.0.113.7:20007" in note
            await pilot.press("escape")
            await pilot.pause(0.2)
        assert calls_of(log) == ["status --json", "add --check --json", "add --yes --no-wait --json --expect=h3-04:20007 -- -=Desert Bus=-",
                                 "status --json"]

    asyncio.run(go())


def test_f7_add_lobby_abort_adds_nothing(tmp_path, monkeypatch):
    tool, log = add_tool(tmp_path, READY, {})
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            await pilot.press("a")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Form))
            await pilot.click("#yes")
            assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
            await pilot.click("#no")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))  # back on F7
            await pilot.press("escape")
            await pilot.pause(0.3)
        assert calls_of(log) == ["status --json", "add --check --json", "status --json"]

    asyncio.run(go())


def test_add_lobby_is_in_the_checklist_and_the_help():
    from oni_rcon.app import GUIDE
    from oni_rcon.tenant import checklist_text
    text, _ = checklist_text([{"ok": True, "text": "Halo 3 is installed", "next": ""}])
    assert "Add a lobby: F7 → ADD LOBBY (A)" in text
    rows = dict(dict(TenantApp.GUIDE)["F7  START / STOP  ·  your lobbies"])
    assert "F7 → ADD LOBBY (A)" in rows["Add a lobby"]
    assert all("F7  START" not in section for section, _ in GUIDE)  # the fleet console's help is unchanged


def test_f7_add_remove_and_restore_fit_one_line_each_at_80_columns(tmp_path, monkeypatch):
    tool, log = add_tool(tmp_path, FULL)
    tool.write_text(tool.read_text().replace(
        "print('[]')\nelif a[:2]",
        "print(json.dumps([{'lobby': 'h3-05', 'name': 'x', 'folder': 'h3-05-1', 'days_left': 6}]))\nelif a[:2]", 1))
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(80, 32)) as pilot:
            await pilot.press("f7")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel))
            await pilot.pause()
            for button_id in ("add", "remove", "restore"):
                button = app.screen.query_one("#" + button_id)
                assert button.region.height == 3 and button.region.width >= len(str(button.label)) + 2
                assert 0 <= button.region.x < button.region.right <= 80

    asyncio.run(go())


def test_add_answer_skips_a_stray_line_after_the_json():
    from oni_rcon.tenant import add_answer
    assert add_answer('{"state": "added", "lobby": "h3-04"}\nlogger: something\n')["lobby"] == "h3-04"
    assert add_answer("usage: oni ...") is None


# ---- the setup screen on an IBIGS customer server (a customer opened it wanting a new lobby, 3 Dec 2026) --------
def test_setup_screen_on_a_customer_server_says_another_machine_and_points_at_add_lobby(monkeypatch, tmp_path):
    import re
    from oni_rcon.wizard import SetupApp
    monkeypatch.setenv("IBIGS_ONI_TENANT", "1")

    async def go():
        app = SetupApp(tmp_path / "s.toml", [Server(name="h3-01", host="127.0.0.1", port=20001, password="x")],
                       "Administrator", False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.6)
            text = re.sub(r"<[^>]+>", "", app.export_screenshot()).replace("&#160;", " ").replace("&#x27;", "'")
        assert "another machine" in text and "F7 → ADD LOBBY" in text
        assert "dedicated.toml" not in text and "[rcon]" not in text

    asyncio.run(go())


def test_add_server_on_a_customer_console_offers_the_new_lobby_first(tmp_path, monkeypatch):
    from oni_rcon.app import Pick
    tool, log = add_tool(tmp_path, FULL)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(0.3)
            app.action_add_server()
            assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
            assert app.screen.opts[0][1] == "lobby" and "ADD LOBBY" in app.screen.opts[0][0]
            app.screen.dismiss("lobby")
            assert await wait_for(pilot, lambda: isinstance(app.screen, PowerPanel) and app.screen.is_mounted
                                  and bool(app.screen.query("#power-target"))
                                  and app.screen.query_one("#power-target").is_mounted)
            assert app.return_value is None  # the console stays open
            await pilot.press("escape")
            assert await wait_for(pilot, lambda: not isinstance(app.screen, PowerPanel))

    asyncio.run(go())
