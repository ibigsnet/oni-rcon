"""IBIGS F12 > Playlist: a lobby's own games, edited through the `oni playlist ... LOBBY` helper commands (ibigs.37)."""
import asyncio
import json
import stat

from textual.widgets import Select

from oni_rcon.app import Confirm
from oni_rcon.config import Server
from oni_rcon.demo import serve_fakes
from oni_rcon.lobby_playlist_ui import GameSettings, LobbyPlaylist, Slider, setting_note
from oni_rcon.tenant import Notice, TenantApp, checklist_text

FIELDS = [
    {"word": "sprint", "kind": "choice", "since": "0.10.0", "saved": True, "default": "off", "label": "Sprint",
     "choices": [["off", "Off"], ["unlimited", "Unlimited"], ["stamina", "Stamina: runs out, refills when walking"]]},
    {"word": "sprint_speed", "kind": "int", "lo": 110, "hi": 200, "step": 5, "unit": "%", "default": 150,
     "since": "0.10.0", "saved": True, "needs": ["sprint", ["unlimited", "stamina"]], "label": "Sprint speed"},
    {"word": "sprint_seconds", "kind": "float", "lo": 1, "hi": 30, "step": 1, "unit": " s", "default": 5,
     "since": "0.10.0", "saved": True, "needs": ["sprint", ["stamina"]], "label": "Sprint lasts"},
    {"word": "weight", "kind": "int", "lo": 1, "hi": 100, "step": 1, "default": 1, "since": "0.10.0", "saved": True,
     "label": "How often it comes up (weight)"},
    {"word": "teams", "kind": "tri", "since": "0.10.0", "saved": True, "label": "Teams", "on": "Teams",
     "off": "Free for all"},
    {"word": "name", "kind": "text", "max": 48, "since": "0.10.0", "saved": True,
     "label": "Name on the vote and the server list"},
    {"word": "auto_teams", "kind": "choice", "since": "0.10.11", "saved": False, "default": "on",
     "choices": [["on", "On: the server's usual shuffle"], ["off", "Off: teams stay as they are"]],
     "label": "Shuffle teams before this game"},
]


def game(n, map_, game_, saved=False, sprint="off", badges=()):
    settings = {"sprint": sprint, "sprint_speed": "150", "sprint_seconds": "5", "weight": "1", "teams": "default",
                "name": "", "auto_teams": "on"}
    hidden = [] if sprint == "stamina" else ["sprint_seconds"] if sprint == "unlimited" \
        else ["sprint_speed", "sprint_seconds"]
    return {"n": n, "map": map_, "game": game_, "name": "", "coop": False, "saved": saved, "badges": list(badges),
            "settings": settings, "hidden": hidden,
            "locked": {"auto_teams": "not available for a saved map or game type"} if saved else {}}


STATE = {"lobby": "h3-01", "name": "Big Mix", "game_version": "0.10.12", "running": True, "players": [],
         "file": "playlists/mix.json", "shared_with": [], "can_edit": True, "why": "", "problems": [],
         "when": "Changes take effect from the next vote; the game being played now doesn't change and players stay on.",
         "games": [game(1, "Guardian", "Slayer"), game(2, "Valhalla", "Team Slayer", badges=["Weight 2"]),
                   game(3, "Desert Bus", "Slayer", saved=True)],
         "fields": FIELDS, "undo": {"what": "every game: sprint unlimited", "when": 0},
         "world_note": "World settings set here (sprint, player size, movement) replace a saved map's own world "
                       "settings for that game; oni copies the map's own ones in first, so nothing is lost."}


def fake_tool(tmp_path, state=STATE):
    log = tmp_path / "calls.log"
    tool = tmp_path / "oni"
    tool.write_text("#!/bin/sh\n"
                    f"echo \"$@\" >> {log}\n"
                    "case \"$1 $2\" in\n"
                    "  'status --json') echo '[{\"service\": \"h3-01\", \"running\": true, \"players\": []}]' ;;\n"
                    f"  'playlist show') cat {tmp_path / 'state.json'} ;;\n"
                    "  playlist*) echo '{\"lobby\": \"h3-01\", \"state\": \"applied\", \"text\": \"Saved: every game: "
                    "sprint unlimited. The server took it: from the next vote.\"}' ;;\n"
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


def calls_of(log):
    return [c for c in log.read_text().splitlines() if not c.startswith(("checklist", "restore --json"))]


def run(tmp_path, monkeypatch, steps, state=STATE):
    tool, log = fake_tool(tmp_path, state)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(140, 48)) as pilot:
            await pilot.pause(0.2)
            app.run_worker(app.lobby_playlist("h3-01"))
            assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist)
                                  and app.screen.query("#lp-games") and app.screen.query_one("#lp-games").row_count)
            await steps(app, pilot)
    asyncio.run(go())
    return calls_of(log)


def test_sprint_on_for_every_game_from_all_games(tmp_path, monkeypatch):
    async def steps(app, pilot):
        await pilot.press("g")
        assert await wait_for(pilot, lambda: isinstance(app.screen, GameSettings))
        s = app.screen
        # every setting starts as "leave each game as it is"; a game type's name isn't offered for all games
        assert s.query_one("#gs-sprint", Select).value == "__keep__" and not s.query("#gs-name")
        assert s.query_one("#row-sprint_speed").display  # leave-as-is shows the sprint rows for games that have it
        s.query_one("#gs-sprint", Select).value = "unlimited"
        await pilot.pause()
        assert s.query_one("#row-sprint_speed").display and not s.query_one("#row-sprint_seconds").display
        await pilot.click("#all")
        assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist) and app.screen.message)
        assert "The server took it" in app.screen.message
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps)
    assert "playlist set-all h3-01 sprint=unlimited --json" in calls


def test_one_game_stamina_shows_its_sliders_and_off_hides_them(tmp_path, monkeypatch):
    async def steps(app, pilot):
        await pilot.press("enter")
        assert await wait_for(pilot, lambda: isinstance(app.screen, GameSettings))
        s = app.screen
        assert s.query_one("#gs-sprint", Select).value == "off"
        assert not s.query_one("#row-sprint_speed").display and not s.query_one("#row-sprint_seconds").display
        s.query_one("#gs-sprint", Select).value = "stamina"
        await pilot.pause()
        assert s.query_one("#row-sprint_speed").display and s.query_one("#row-sprint_seconds").display
        sl = s.query_one("#gs-sprint_seconds", Slider)
        sl.focus()
        await pilot.press("right", "right", "right")
        assert sl.value == 8
        await pilot.press("end")
        assert sl.value == 30
        await pilot.press("right")
        assert sl.value == 30  # held at the end of its range
        await pilot.press("left")
        await pilot.click("#save")
        assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist) and app.screen.message)
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps)
    assert "playlist set h3-01 1 sprint=stamina sprint_seconds=29 --json" in calls


def test_a_saved_map_game_shows_only_what_it_can_take_and_says_why(tmp_path, monkeypatch):
    async def steps(app, pilot):
        t = app.screen.query_one("#lp-games")
        assert await wait_for(pilot, lambda: t.row_count == 3)
        t.move_cursor(row=2)
        await pilot.pause(0.1)
        await pilot.press("enter")
        assert await wait_for(pilot, lambda: isinstance(app.screen, GameSettings))
        s = app.screen
        assert "Desert Bus" in s.t
        assert not s.query("#gs-auto_teams") and s.query("#gs-sprint")
        note = str(s.query_one("#gs-note").render())
        assert "replace a saved map's own world settings" in note and "saved map or game type" in note
        await pilot.press("escape")
        assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist))
        await pilot.press("escape")
    assert set(run(tmp_path, monkeypatch, steps)) == {"playlist show h3-01 --json"}  # read only, nothing changed


def test_find_move_remove_and_undo(tmp_path, monkeypatch):
    async def steps(app, pilot):
        s = app.screen
        s.query_one("#lp-filter").value = "valhala"  # fuzzy: a typo still finds it
        await pilot.pause()
        assert s.rows == [1]
        s.query_one("#lp-games").focus()
        await pilot.press("left_square_bracket")
        assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist) and app.screen is not s)
        s2 = app.screen
        await pilot.press("delete")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        await pilot.click("#yes")
        assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist) and app.screen is not s2)
        await pilot.press("u")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        assert "every game: sprint unlimited" in str(app.screen.b)
        await pilot.click("#yes")
        assert await wait_for(pilot, lambda: isinstance(app.screen, LobbyPlaylist) and app.screen.message)
        await pilot.press("escape")
    calls = run(tmp_path, monkeypatch, steps)
    assert [c for c in calls if not c.startswith("playlist show")] == [
        "playlist move h3-01 2 1 --json", "playlist remove h3-01 1 --json", "playlist undo h3-01 --json"]


def test_a_lobby_on_one_map_is_told_how_to_get_a_playlist(tmp_path, monkeypatch):
    one = {**STATE, "games": [], "can_edit": False, "file": "",
           "why": "This lobby plays one map and game type, not a playlist. To play several games: F3 PLAYLISTS > NEW, "
                  "then USE ON LOBBIES."}
    tool, log = fake_tool(tmp_path, one)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(140, 48)) as pilot:
            app.run_worker(app.lobby_playlist("h3-01"))
            assert await wait_for(pilot, lambda: isinstance(app.screen, Notice) and app.screen.is_mounted
                                  and bool(app.screen.query("#no")) and app.screen.query_one("#no").is_mounted)
            assert "F3 PLAYLISTS" in app.screen.body
            await pilot.press("escape")
            assert await wait_for(pilot, lambda: not isinstance(app.screen, Notice))
    asyncio.run(go())


def test_playlist_is_in_f12_the_checklist_and_the_help():
    text, _ = checklist_text([{"ok": True, "text": "Halo 3 is installed", "next": ""}])
    assert "F12 → Playlist" in text
    rows = dict(dict(TenantApp.GUIDE)["F12 › PLAYLIST  ·  the games a lobby plays"])
    assert "ALL GAMES" in rows["Every game at once"]
    assert setting_note(STATE, [STATE["games"][0]]) == ""  # a stock map: nothing to say about world settings


def test_no_file_keys_in_what_the_screens_say():
    from oni_rcon import lobby_playlist_ui
    from oni_rcon.lobby_playlist_ui import PLAYLIST_GUIDE
    words = " ".join(t for _, rows in [PLAYLIST_GUIDE] for _, t in rows)
    for key in ("sprint_speed", "voice_team_only", "auto_teams", "world:", ".json", "dedicated.toml", "set-all"):
        assert key not in words, key
    assert "oni playlist" in lobby_playlist_ui.__doc__  # the how is for developers only
