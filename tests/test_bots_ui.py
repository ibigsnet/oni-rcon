"""IBIGS F12 > Bots (ibigs.38): a DJ for a lobby's voice chat, every change through `oni bot ... --json`."""
import asyncio
import json
import stat

import pytest
from textual.widgets import Button, Input

from oni_rcon.app import Confirm, Form, Pick
from oni_rcon.bots_ui import BOTS_GUIDE, BotsScreen, music_args, music_choices
from oni_rcon.config import Server
from oni_rcon.demo import serve_fakes
from oni_rcon.tenant import Notice, TenantApp, checklist_text

SONGS = [{"file": "Intro.wav", "seconds": 95.0, "size": 1, "why": None},
         {"file": "Sets/Long Mix.wav", "seconds": 0, "size": 1, "why": "too long (a song can be up to 10 minutes)"},
         {"file": "Outro.wav", "seconds": 200.0, "size": 1, "why": None}]
BOT = {"id": "h3-01-1", "lobby": "h3-01", "name": "DJ Nova", "state": "playing", "state_text": "playing",
       "song": "Intro.wav", "music": "all", "shuffle": True, "loop": True, "enabled": True, "listeners": 3,
       "music_text": "the whole Music folder, shuffled, on a loop"}
STATE = {"bots": [BOT], "songs": SONGS, "max": 8, "note": "Use music you have the right to play.",
         "lobbies": [{"lobby": "h3-01", "name": "Arena", "running": True, "game_version": "0.10.12", "can_add": True,
                      "why": "", "bots": 1},
                     {"lobby": "h3-02", "name": "Old", "running": True, "game_version": "0.10.10",
                      "can_add": False, "why": "bots need game version 0.10.11 or newer; this lobby runs 0.10.10.",
                      "bots": 0}]}


def fake_tool(tmp_path, state=STATE):
    log = tmp_path / "calls.log"
    tool = tmp_path / "oni"
    tool.write_text("#!/bin/sh\n"
                    f"echo \"$@\" >> {log}\n"
                    "case \"$1 $2\" in\n"
                    "  'status --json') echo '[{\"service\": \"h3-01\", \"running\": true, \"players\": []}]' ;;\n"
                    f"  'bot list') cat {tmp_path / 'state.json'} ;;\n"
                    "  bot*) echo '{\"lobby\": \"h3-01\", \"name\": \"DJ\", \"state\": \"added\", \"text\": \"DJ joined "
                    "h3-01 and plays Intro.wav. Use music you have the right to play.\"}' ;;\n"
                    f"  'dj status') cat {tmp_path / 'dj.json'} 2>/dev/null || exit 2 ;;\n"
                    "  dj*) echo '{\"state\": \"on\", \"text\": \"song requests are on for h3-01.\", \"lobbies\": "
                    "[\"h3-01\"]}' ;;\n"
                    "  *) echo '[]' ;;\n"
                    "esac\n")
    tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "state.json").write_text(json.dumps(state))
    return tool, log


async def wait_for(pilot, cond, n=100):
    for _ in range(n):
        await pilot.pause(0.05)
        if cond():
            return True
    return False


def run(tmp_path, monkeypatch, steps, state=STATE, size=(80, 32)):
    tool, log = fake_tool(tmp_path, state)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=size) as pilot:
            await pilot.pause(0.2)
            app.run_worker(app.lobby_bots())
            assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen))
            assert await wait_for(pilot, lambda: bool(str(app.screen.query_one("#bt-note").render())))
            await pilot.pause()
            await steps(app, pilot)
    asyncio.run(go())
    return [c for c in log.read_text().splitlines() if c.startswith(("bot ", "dj on", "dj off", "dj kicks"))]


DJ = {"on": False, "state": "off", "text": "song requests are off", "how": "x", "note": "x", "lobbies": [
    {"lobby": "h3-01", "name": "Arena", "running": True, "on": False, "can": True, "why": "", "state_text": "off"},
    {"lobby": "h3-02", "name": "Old", "running": True, "on": False, "can": False,
     "why": "song requests need game version 0.10.12 or newer; this lobby runs 0.10.10.", "state_text": "off"}]}


def test_song_requests_turn_on_with_one_button_and_one_question(tmp_path, monkeypatch):
    (tmp_path / "dj.json").write_text(json.dumps(DJ))

    async def steps(app, pilot):
        s = app.screen
        assert str(s.query_one("#requests", Button).label) == "TURN ON SONG REQUESTS"
        assert "SONG REQUESTS: off" in str(s.query_one("#bt-requests").render())
        await pilot.press("r")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        assert "!dj" in app.screen.b and "right to play" in app.screen.b and "h3-02" not in app.screen.b
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        assert app.screen.message == "Song requests are on for h3-01."
        await pilot.press("escape")
    assert "dj on h3-01 --json" in run(tmp_path, monkeypatch, steps)


def test_song_requests_that_are_on_say_so_and_turn_off_after_a_question(tmp_path, monkeypatch):
    rows = [{**DJ["lobbies"][0], "on": True, "state_text": "playing"}, DJ["lobbies"][1]]
    (tmp_path / "dj.json").write_text(json.dumps({**DJ, "on": True, "state": "ready", "lobbies": rows}))

    async def steps(app, pilot):
        assert str(app.screen.query_one("#requests", Button).label) == "TURN OFF SONG REQUESTS"
        line = str(app.screen.query_one("#bt-requests").render())
        assert "on." in line and "h3-01: playing" in line and "h3-02" not in line
        await pilot.press("r")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(False)
        # Cancel reloads the bot list asynchronously. Wait for the new controls to be mounted.
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.is_mounted
                              and bool(app.screen.query("#requests")) and app.screen.query_one("#requests").is_mounted)
        await pilot.pause()
        await pilot.press("r")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("escape")
    assert [c for c in run(tmp_path, monkeypatch, steps) if c.startswith("dj o")] == ["dj off --json"]


def on_with(kicks):
    return {**DJ, "on": True, "state": "ready", "kicks": kicks, "kicks_what": "Auto-kick is the DJ removing players. Staff "
            "are never kicked.", "lobbies": [{**DJ["lobbies"][0], "on": True, "state_text": "playing"}]}


@pytest.mark.parametrize("size", [(80, 24), (80, 32)])
@pytest.mark.parametrize("kicks,label,verb", [(False, "AUTO-KICK: OFF", "on"), (True, "AUTO-KICK: ON", "off")])
def test_auto_kick_is_the_hosts_choice_after_one_question(tmp_path, monkeypatch, kicks, label, verb, size):
    """16 Dec 2026: a host had to let a player back in whom the DJ had kicked; now it kicks only where the host says so."""
    (tmp_path / "dj.json").write_text(json.dumps(on_with(kicks)))

    async def steps(app, pilot):
        assert str(app.screen.query_one("#autokick", Button).label) == label
        assert f"auto-kick: {'on' if kicks else 'off'}" in str(app.screen.query_one("#bt-requests").render())
        for b in app.screen.query(Button):                      # an 80x24 window still shows every button whole
            assert b.region.bottom <= size[1], b.id
            assert b.region.width >= len(str(b.label)) and b.region.right <= 80 and b.region.height == 1, b.id
        await pilot.press("k")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        assert "Staff are never kicked" in app.screen.b
        app.screen.dismiss(False)
        # Cancel reloads the bot list asynchronously. Wait for the new controls to be mounted.
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.is_mounted
                              and bool(app.screen.query("#autokick")) and app.screen.query_one("#autokick").is_mounted)
        await pilot.pause()
        await pilot.press("k")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("escape")
    assert [c for c in run(tmp_path, monkeypatch, steps, size=size) if c.startswith("dj kicks")] == [f"dj kicks {verb} --json"]


@pytest.mark.parametrize("dj", [DJ, {**DJ, "kicks": False}, {k: v for k, v in on_with(False).items() if k != "kicks"}])
def test_no_auto_kick_button_while_requests_are_off_or_the_helper_is_older(tmp_path, monkeypatch, dj):
    (tmp_path / "dj.json").write_text(json.dumps(dj))

    async def steps(app, pilot):
        assert not app.screen.query("#autokick")
        await pilot.press("k")
        await pilot.pause(0.2)
        assert isinstance(app.screen, BotsScreen)
        await pilot.press("escape")
    run(tmp_path, monkeypatch, steps)


def test_no_lobby_new_enough_says_why_and_turns_nothing_on(tmp_path, monkeypatch):
    (tmp_path / "dj.json").write_text(json.dumps({**DJ, "lobbies": [DJ["lobbies"][1]]}))

    async def steps(app, pilot):
        await pilot.press("r")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Notice))
        assert "0.10.12 or newer" in app.screen.body
        app.screen.dismiss(None)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen))
        await pilot.press("escape")
    assert not [c for c in run(tmp_path, monkeypatch, steps) if c.startswith("dj o")]


def test_an_older_helper_shows_the_screen_as_before(tmp_path, monkeypatch):
    async def steps(app, pilot):
        assert not app.screen.query("#requests") and not app.screen.query("#bt-requests")
        await pilot.press("r")
        await pilot.pause(0.3)
        assert isinstance(app.screen, BotsScreen)
        await pilot.press("escape")
    run(tmp_path, monkeypatch, steps)


def test_the_screen_lists_each_bot_with_its_state_and_its_buttons(tmp_path, monkeypatch):
    async def steps(app, pilot):
        s = app.screen
        t = s.query_one("#bt-bots")
        assert t.row_count == 1
        row = [str(c) for c in t.get_row_at(0)]
        assert row[0] == "h3-01" and row[1] == "DJ Nova" and "playing Intro.wav" in row[2] and "3 players" in row[2]
        assert "right to play" in str(s.query_one("#bt-note").render())
        assert not s.query_one("#next", Button).disabled and str(s.query_one("#power", Button).label) == "TURN OFF"
        await pilot.press("s")
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("n")
        await pilot.pause(1.0)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps)
    assert "bot stop h3-01 DJ Nova --json" in calls and "bot next h3-01 DJ Nova --json" in calls


def test_add_dj_bot_asks_the_lobby_the_name_and_the_music(tmp_path, monkeypatch):
    async def steps(app, pilot):
        await pilot.press("a")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss("h3-01")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Form))
        app.screen.query_one("#field-name", Input).value = "DJ Nova 2"
        app.screen.submit()
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick) and "WHAT DOES IT PLAY" in app.screen.t)
        values = [v for _l, v in app.screen.opts]
        assert values[:2] == ["all-shuffle", "all-order"] and "bad:Sets/Long Mix.wav" in values
        app.screen.dismiss("all-shuffle")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick) and "WHEN IT ENDS" in app.screen.t)
        app.screen.dismiss("loop")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        assert "right to play" in app.screen.b
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        assert "joined h3-01" in app.screen.message
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps)
    assert "bot add h3-01 DJ Nova 2 --music all --shuffle --loop --json" in calls


def test_a_lobby_too_old_for_bots_is_told_plainly(tmp_path, monkeypatch):
    async def steps(app, pilot):
        await pilot.press("a")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss("h3-02")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Notice))
        assert "0.10.11 or newer" in app.screen.body
        app.screen.dismiss(None)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen))
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps)
    assert not [c for c in calls if c.startswith("bot add")]


def test_no_songs_says_how_to_add_music_and_adds_nothing(tmp_path, monkeypatch):
    state = {**STATE, "bots": [], "songs": []}

    async def steps(app, pilot):
        assert "Upload folder" in str(app.screen.query_one("#bt-note").render())
        await pilot.press("a")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss("h3-01")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Form))
        app.screen.submit()
        assert await wait_for(pilot, lambda: isinstance(app.screen, Notice))
        assert "Music folder" in app.screen.body and "right to play" in app.screen.body
        app.screen.dismiss(None)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen))
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps, state)
    assert calls == ["bot list --json", "bot list --json"]


def test_remove_asks_first_and_off_turns_into_on(tmp_path, monkeypatch):
    state = {**STATE, "bots": [{**BOT, "enabled": False, "state": "off", "state_text": "switched off"}]}

    async def steps(app, pilot):
        s = app.screen
        assert str(s.query_one("#power", Button).label) == "TURN ON" and s.query_one("#play", Button).disabled
        await pilot.press("o")
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("delete")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps, state)
    assert "bot on h3-01 DJ Nova --json" in calls and "bot remove h3-01 DJ Nova --json" in calls


def test_music_choices_and_arguments_and_the_help_page():
    assert music_args("all-order", False) == ["--music", "all"]
    assert music_args("song:Sets/a b.wav", True) == ["--music", "Sets/a b.wav", "--loop"]
    assert [v for _l, v in music_choices([])] == []
    text = " ".join(t for _h, t in BOTS_GUIDE[1])
    for word in ("dedicated.toml", "allow_bots", "bots.run", "docker", "container", "key"):
        assert word not in text
    lines, _done = checklist_text([])
    assert "F12 → Bots" in lines
