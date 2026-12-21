"""The lobby SETTINGS screen (F12) offers the end-of-game vote's size: "Games on the end-of-game vote" (2 to 7, or no
vote) and "None of the above on the vote", only when the server's game can take them (Project Reclaimer 0.10.13+).
It sends only a row that changed, names a playlist that sets its own vote, and asks first before saving a vote that
players on 0.10.12 or older games can't use."""
import asyncio
import json

from textual.widgets import Select

from oni_rcon.app import Confirm, Form, Pick
from oni_rcon.config import Server
from oni_rcon.demo import serve_fakes
from oni_rcon.tenant import (TenantApp, checklist_text, vote_changes, vote_fields, vote_note, vote_warning)

LOBS = [{"service": "h3-01", "name": "Desert Bus", "running": True, "players": [], "max": 16}]
BASE = {"lobby": "h3-01", "name": "Desert Bus", "max_players": 16, "min_players": 2, "map": "Valhalla",
        "game": "Slayer", "playlist": "", "running": True, "players": [], "live": True}
NEW = {**BASE, "hidden": False, "report_games": True, "stats_off_for_machine": False, "game_version": "0.10.13",
       "can_hide": True, "can_stats": True, "vote_choices": 3, "vote_veto": True, "can_vote": True,
       "playlist_vote": []}


def test_rows_offer_the_current_choice_first_and_only_from_0_10_13():
    rows = {k: v for k, _, v in vote_fields(NEW)}
    assert [v for _, v in rows["vote_choices"]] == ["3", "2", "4", "5", "6", "7", "0"]
    assert [v for _, v in rows["vote_veto"]] == ["on", "off"]
    rows = {k: v for k, _, v in vote_fields({**NEW, "vote_choices": 6, "vote_veto": False})}
    assert rows["vote_choices"][0][1] == "6" and rows["vote_veto"][0][1] == "off"
    assert "8" not in [v for _, v in rows["vote_choices"]] and "9" not in [v for _, v in rows["vote_choices"]]
    old = {**NEW, "game_version": "0.10.12", "can_vote": False}
    assert vote_fields(old) == [] and "0.10.12" in vote_note(old) and "F9" in vote_note(old)
    assert vote_fields(BASE) == [] and vote_note(BASE) == ""      # an older oni helper: neither row, no words
    unknown = {**NEW, "game_version": "", "can_vote": False}
    assert vote_fields(unknown) == [] and "F7" in vote_note(unknown)


def test_the_note_says_who_cant_vote_and_names_a_playlists_own():
    note = vote_note(NEW)
    assert "0.10.12 or older" in note and "3 games with None of the above" in note and "next vote" in note
    assert "playlist" not in note
    own = {**NEW, "playlist_vote": [{"file": "big.playlist.json", "name": "Big Team", "vote_choices": 6,
                                     "vote_veto": False}]}
    assert '"Big Team" sets its own vote (6 games, None of the above off)' in vote_note(own)
    nameless = {**NEW, "playlist_vote": [{"file": "p.json", "name": "", "vote_choices": 0}]}
    assert '"p.json" sets its own vote (no vote)' in vote_note(nameless)


def test_only_a_changed_row_is_sent():
    assert vote_changes(NEW, {"vote_choices": "3", "vote_veto": "on"}) == []
    assert vote_changes(NEW, {"vote_choices": "5", "vote_veto": "off"}) == ["vote_choices=5", "vote_veto=off"]
    assert vote_changes({**NEW, "vote_choices": 5}, {"vote_choices": "3", "vote_veto": "on"}) == ["vote_choices=3"]
    assert vote_changes({**NEW, "vote_veto": False}, {"vote_veto": "on"}) == ["vote_veto=on"]
    assert vote_changes(NEW, {"vote_choices": "0"}) == ["vote_choices=0"]
    assert vote_changes(BASE, {"max_players": "20"}) == []
    assert vote_changes(NEW, {"vote_choices": "", "vote_veto": ""}) == []     # a row read before it had a value


def test_the_warning_is_for_any_vote_but_three_games_with_none_of_the_above():
    for got in ({"vote_choices": "5"}, {"vote_choices": "2"}, {"vote_choices": "7", "vote_veto": "on"},
                {"vote_veto": "off"}, {"vote_choices": "3", "vote_veto": "off"}):
        words = vote_warning(NEW, got)
        assert "0.10.12 or older can't vote" in words and "0.10.13 or newer vote as usual" in words, got
    assert "5 games:" in vote_warning(NEW, {"vote_choices": "5"})
    assert "3 games without None of the above" in vote_warning(NEW, {"vote_veto": "off"})
    assert vote_warning(NEW, {"vote_choices": "3", "vote_veto": "on"}) == ""        # nothing changed
    assert vote_warning(NEW, {"vote_choices": "0", "vote_veto": "off"}) == ""       # no vote: nobody is left out
    assert vote_warning({**NEW, "vote_choices": 6}, {"vote_choices": "3", "vote_veto": "on"}) == ""  # back to 3
    assert vote_warning({**NEW, "vote_choices": 6}, {"vote_choices": "6", "max_players": "20"}) == ""  # not changed
    assert "6 games:" in vote_warning(NEW, {"vote_choices": "6", "vote_veto": ""})       # a blank row: as it is


def test_player_facing_words_name_no_settings_keys():
    own = {**NEW, "playlist_vote": [{"file": "big.playlist.json", "name": "Big", "vote_choices": 6}]}
    rows = vote_fields(NEW)
    words = " ".join([label for _, label, _ in rows] + [c for _, _, choices in rows for c, _ in choices])
    words +=vote_note(own) + vote_note({**NEW, "can_vote": False}) + vote_warning(NEW, {"vote_choices": "5"})
    for key in ("vote_choices", "vote_veto", "dedicated.toml", "RECLAIMER_", "ballot", "veto"):
        assert key not in words, key
    text, _ = checklist_text([{"ok": True, "text": "Halo 3 is installed", "next": ""}])
    assert "end-of-game vote: F12 → Lobby settings" in text
    rows = dict(dict(TenantApp.GUIDE)["F12 › PLAYLIST  ·  the games a lobby plays"])
    assert "F12 → Lobby settings" in rows["The vote"] and "2 to 7" in rows["The vote"]


def run_settings(tmp_path, monkeypatch, settings, choose, confirm=None):
    """Open F12 → Lobby settings against a stand-in oni helper, set the rows, SAVE; answer the warning when one shows
    (confirm True/False) and record whether it showed. Returns (the rows shown, the helper's calls, the warning)."""
    log = tmp_path / "calls.log"
    tool = tmp_path / "oni"
    answers = {"status": json.dumps(LOBS), "settings": json.dumps(settings)}
    tool.write_text("\n".join([
        "#!/usr/bin/python3", "import json, sys",
        f"open({str(log)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')",
        f"A = {answers!r}", "a = sys.argv[1:]",
        "if a[0] == 'settings' and len(a) > 3:",
        "    print(json.dumps({'lobby': a[1], 'state': 'applied', 'text': 'done: from the next vote'})); sys.exit(0)",
        "print(A.get(a[0], 'ok'))"]) + "\n")
    tool.chmod(0o755)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))
    seen = {"warning": None}

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=(140, 48)) as pilot:
            await pilot.pause(0.3)
            await pilot.press("f12")
            for _ in range(120):
                await pilot.pause(0.05)
                if isinstance(app.screen, Pick) and app.screen.is_mounted:
                    break
            app.screen.dismiss("settings")
            for _ in range(120):
                await pilot.pause(0.05)
                if isinstance(app.screen, Form) and app.screen.is_mounted and app.screen.query("#field-max_players"):
                    break
            # a Select takes its first value when it mounts: until then SAVE would read it as blank (a slow CI
            # runner showed it), so wait for every row to have one
            for _ in range(120):
                if all(isinstance(s.value, str) for s in app.screen.query(Select)):
                    break
                await pilot.pause(0.05)
            seen["fields"] = [k for k, *_ in app.screen.fields]
            seen["note"] = app.screen.note
            for key, value in choose.items():
                app.screen.query_one(f"#field-{key}").value = value
            app.screen.submit()
            for _ in range(40):
                await pilot.pause(0.05)
                if isinstance(app.screen, Confirm) and app.screen.is_mounted:
                    seen["warning"] = app.screen.b
                    app.screen.dismiss(bool(confirm))
                    break
            await pilot.pause(1.0)
    asyncio.run(go())
    return seen, (log.read_text().splitlines() if log.exists() else [])


def test_more_games_from_the_settings_screen_asks_first_then_saves(tmp_path, monkeypatch):
    seen, calls = run_settings(tmp_path, monkeypatch, NEW, {"vote_choices": "6"}, confirm=True)
    assert "vote_choices" in seen["fields"] and "vote_veto" in seen["fields"]
    assert "0.10.12 or older" in seen["note"]
    assert seen["warning"] and "can't vote on 6 games" in seen["warning"]
    assert "settings h3-01 vote_choices=6 --json" in calls


def test_saying_no_to_the_warning_saves_nothing(tmp_path, monkeypatch):
    seen, calls = run_settings(tmp_path, monkeypatch, NEW, {"vote_choices": "4", "vote_veto": "off",
                                                            "max_players": "20"}, confirm=False)
    assert "4 games without None of the above" in seen["warning"]
    assert not [c for c in calls if c.startswith("settings h3-01 ") and "=" in c]


def test_back_to_three_with_none_of_the_above_saves_without_asking(tmp_path, monkeypatch):
    seen, calls = run_settings(tmp_path, monkeypatch, {**NEW, "vote_choices": 5, "vote_veto": False},
                               {"vote_choices": "3", "vote_veto": "on"})
    assert seen["warning"] is None
    assert "settings h3-01 vote_choices=3 vote_veto=on --json" in calls


def test_no_vote_saves_without_asking(tmp_path, monkeypatch):
    seen, calls = run_settings(tmp_path, monkeypatch, NEW, {"vote_choices": "0"})
    assert seen["warning"] is None and "settings h3-01 vote_choices=0 --json" in calls


def test_an_older_game_or_helper_shows_neither_row(tmp_path, monkeypatch):
    old = {**NEW, "game_version": "0.10.12", "can_vote": False}
    seen, calls = run_settings(tmp_path, monkeypatch, old, {"max_players": "24"})
    assert "vote_choices" not in seen["fields"] and "vote_veto" not in seen["fields"]
    assert "0.10.12" in seen["note"] and "F9" in seen["note"]
    assert "settings h3-01 max_players=24 --json" in calls
    seen, calls = run_settings(tmp_path, monkeypatch, BASE, {"max_players": "20"})
    assert "vote_choices" not in seen["fields"] and "settings h3-01 max_players=20 --json" in calls
