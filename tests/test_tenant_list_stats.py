"""IBIGS 0.9.0+ibigs.34: the lobby SETTINGS screen (F12) offers "Server list" (listed / hidden) and "Stats & EXP"
(on / off), each only when the server's game can take it, and sends only a choice that changed."""
import asyncio
import json

import pytest

from oni_rcon.app import Form, Pick
from oni_rcon.config import Server
from oni_rcon.demo import serve_fakes
from oni_rcon.tenant import TenantApp, toggle_changes, toggle_fields, toggle_note

LOBS = [{"service": "h3-01", "name": "Desert Bus", "running": True, "players": [], "max": 16}]
BASE = {"lobby": "h3-01", "name": "Desert Bus", "max_players": 16, "min_players": 2, "map": "Valhalla",
        "game": "Slayer", "playlist": "", "running": True, "players": [], "live": True}
NEW = {**BASE, "hidden": False, "report_games": True, "stats_off_for_machine": False, "game_version": "0.10.12",
       "can_hide": True, "can_stats": True}


def test_rows_offer_the_current_choice_first_and_only_what_the_server_can_take():
    rows = {k: v for k, _, v in toggle_fields(NEW)}
    assert [v for _, v in rows["listing"]] == ["listed", "hidden"] and [v for _, v in rows["stats"]] == ["on", "off"]
    rows = {k: v for k, _, v in toggle_fields({**NEW, "hidden": True, "report_games": False})}
    assert rows["listing"][0][1] == "hidden" and rows["stats"][0][1] == "off"
    old = {**NEW, "game_version": "0.10.10", "can_stats": False}
    assert [k for k, *_ in toggle_fields(old)] == ["listing"]
    assert "0.10.10" in toggle_note(old) and "switching Stats & EXP" in toggle_note(old) and "F9" in toggle_note(old)
    assert toggle_fields(BASE) == [] and toggle_note(BASE) == ""      # an older oni helper: neither row, no words
    unknown = {**NEW, "game_version": "", "can_hide": False, "can_stats": False}
    assert toggle_fields(unknown) == [] and "F7" in toggle_note(unknown)


def test_only_a_changed_choice_is_sent():
    assert toggle_changes(NEW, {"listing": "listed", "stats": "on"}) == []
    assert toggle_changes(NEW, {"listing": "hidden", "stats": "off"}) == ["hidden=true", "report_games=off"]
    assert toggle_changes({**NEW, "hidden": True}, {"listing": "listed"}) == ["hidden=false"]
    assert toggle_changes({**NEW, "report_games": False}, {"stats": "on"}) == ["report_games=on"]


def test_player_facing_words_name_no_settings_keys():
    words = " ".join(label for _, _, choices in toggle_fields(NEW) for label, _ in choices)
    words += toggle_note(NEW) + toggle_note({**NEW, "can_stats": False, "game_version": "0.10.2"})
    for key in ("report_games", "hidden =", "dedicated.toml", "stats_server", "RECLAIMER_"):
        assert key not in words
    assert "friends can still join by address" in words


def test_missing_or_unset_controls_never_change_settings():
    assert toggle_changes(NEW, {"listing": "hidden", "stats": ""}) == ["hidden=true"]
    assert toggle_changes({**NEW, "hidden": True}, {"listing": "", "stats": "off"}) == ["report_games=off"]
    assert toggle_changes(NEW, {"listing": None, "stats": None}) == []
    assert toggle_changes(NEW, {"listing": "unknown", "stats": "unknown"}) == []


def run_settings(tmp_path, monkeypatch, settings, choose):
    log = tmp_path / "calls.log"
    tool = tmp_path / "oni"
    answers = {"status": json.dumps(LOBS), "settings": json.dumps(settings)}
    tool.write_text("\n".join([
        "#!/usr/bin/python3", "import json, sys",
        f"open({str(log)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')",
        f"A = {answers!r}", "a = sys.argv[1:]",
        "if a[0] == 'settings' and len(a) > 3:",
        "    print(json.dumps({'lobby': a[1], 'state': 'applied', 'text': 'done'})); sys.exit(0)",
        "print(A.get(a[0], 'ok'))"]) + "\n")
    tool.chmod(0o755)
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))
    seen = {}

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
            else:
                pytest.fail("The lobby picker did not open")
            app.screen.dismiss("settings")
            for _ in range(120):
                await pilot.pause(0.05)
                if not isinstance(app.screen, Form) or not app.screen.is_mounted:
                    continue
                form = app.screen
                if all(form.query(f"#field-{k}") and form.query_one(f"#field-{k}").is_mounted
                       and isinstance(form.query_one(f"#field-{k}").value, str) for k, *_ in form.fields):
                    break
            else:
                pytest.fail("The settings form did not finish loading")
            seen["fields"] = [k for k, *_ in app.screen.fields]
            for key, value in choose.items():
                app.screen.query_one(f"#field-{key}").value = value
            await pilot.pause()
            app.screen.submit()
            for _ in range(120):
                await pilot.pause(0.05)
                if any(line.startswith("settings h3-01 ") and "=" in line for line in log.read_text().splitlines()):
                    break
            else:
                pytest.fail("The helper did not receive the settings change")
    asyncio.run(go())
    return seen["fields"], log.read_text().splitlines()


def test_hiding_and_stats_off_from_the_settings_screen(tmp_path, monkeypatch):
    fields, calls = run_settings(tmp_path, monkeypatch, NEW, {"listing": "hidden", "stats": "off"})
    assert "listing" in fields and "stats" in fields
    assert "settings h3-01 hidden=true report_games=off --json" in calls


def test_back_to_listed_alone_sends_only_that(tmp_path, monkeypatch):
    fields, calls = run_settings(tmp_path, monkeypatch, {**NEW, "hidden": True}, {"listing": "listed"})
    assert "settings h3-01 hidden=false --json" in calls


def test_an_older_helper_shows_neither_row_and_sends_nothing_new(tmp_path, monkeypatch):
    fields, calls = run_settings(tmp_path, monkeypatch, BASE, {"max_players": "24"})
    assert "listing" not in fields and "stats" not in fields
    assert "settings h3-01 max_players=24 --json" in calls
