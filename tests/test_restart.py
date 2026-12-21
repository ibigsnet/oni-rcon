"""An open terminal detects an updated release and offers a console-only restart."""
import asyncio
import json
import os
import subprocess
import sys

import pytest
from test_bots_ui import DJ, STATE, fake_tool, wait_for
from textual.widgets import Button

from oni_rcon import restart
from oni_rcon.app import Confirm, Pick
from oni_rcon.bots_ui import BotsScreen
from oni_rcon.config import Server
from oni_rcon.demo import serve_fakes
from oni_rcon.jobs_ui import UpdateProgress, UpdatesPanel
from oni_rcon.tenant import TenantApp

REAL_FAKE = fake_tool
OLD, NEW = "0.9.0+ibigs.38-abcdef123456", "0.9.0+ibigs.41-abcdef123456"


@pytest.fixture
def release(tmp_path, monkeypatch):
    link = tmp_path / "current"

    def point(to):
        link.unlink(missing_ok=True)
        link.symlink_to(f"/example/releases/{to}")
    monkeypatch.setenv("IBIGS_ONI_CURRENT", str(link))
    monkeypatch.setenv("IBIGS_ONI_RUNNING", OLD)
    monkeypatch.setenv("ONI_WRAPPER", sys.executable)
    point(OLD)
    return point


def test_it_knows_an_old_window_from_a_current_one(release, monkeypatch):
    assert restart.newer_installed() == ""
    release(NEW)
    assert restart.newer_installed() == "0.9.0+ibigs.41"
    release("0.9.0+ibigs.37-abcdef123456")          # a rollback is a change too
    assert restart.newer_installed() == "0.9.0+ibigs.37"
    monkeypatch.setenv("IBIGS_ONI_RUNNING", "")     # run from a source folder: never asks
    assert restart.newer_installed() == ""
    monkeypatch.setenv("IBIGS_ONI_RUNNING", OLD)
    monkeypatch.setenv("IBIGS_ONI_CURRENT", "/nowhere/current")
    assert restart.newer_installed() == ""


@pytest.mark.parametrize("path", ["", "relative", "/nonexistent/console"])
def test_no_restart_without_a_working_console_helper(release, monkeypatch, path):
    release(NEW)
    monkeypatch.delenv("IBIGS_ONI_WRAPPER", raising=False)
    monkeypatch.setenv("ONI_WRAPPER", path)
    assert restart.newer_installed() == ""
    with pytest.raises(FileNotFoundError, match="ONI_WRAPPER"):
        restart.again()


def test_again_starts_the_helper_in_place(tmp_path, monkeypatch):
    monkeypatch.delenv("ONI_WRAPPER", raising=False)
    tool = tmp_path / "oni"
    tool.write_text('#!/bin/sh\necho "started $0 $@ as $$ mark=${IBIGS_ONI_WRAPPED:-none}"\n')
    tool.chmod(0o755)
    p = subprocess.Popen([sys.executable, "-c", "from oni_rcon import restart; restart.again()"], stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "IBIGS_ONI_WRAPPER": str(tool), "PYTHONPATH": "src", "IBIGS_ONI_WRAPPED": "1"})
    assert p.communicate()[0].strip() == f"started {tool} --no-intro as {p.pid} mark=none"


def test_main_restarts_only_when_asked(monkeypatch):
    import inspect

    from oni_rcon import __main__ as m
    src = inspect.getsource(m.main)
    assert src.index('result == "restart-oni"') < src.index("restart.again()") < src.index('if result != "setup"')
    assert restart.RESULT == "restart-oni"


def drive(tmp_path, monkeypatch, steps, size=(80, 32)):
    tool, log = fake_tool(tmp_path)
    (tmp_path / "dj.json").write_text(json.dumps(DJ))
    monkeypatch.setenv("IBIGS_ONI_POWER", str(tool))

    async def go():
        ports, keep = await serve_fakes(tick=False)
        app = TenantApp([Server(port=p, password="demo") for p in ports], by="pytest", intro=False)
        async with app.run_test(size=size) as pilot:
            await pilot.pause(0.2)
            await steps(app, pilot)
        return app.return_value
    return asyncio.run(go()), log.read_text() if log.exists() else ""


def test_f12_on_an_old_window_offers_the_restart(tmp_path, monkeypatch, release):
    async def steps(app, pilot):
        release(NEW)
        await pilot.press("f12")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        assert "0.9.0+ibigs.41" in app.screen.b and "lobbies keep running" in app.screen.b
        app.screen.dismiss(True)
        await pilot.pause(0.3)
    assert drive(tmp_path, monkeypatch, steps)[0] == restart.RESULT


def test_saying_no_asks_no_second_time_and_f12_goes_on(tmp_path, monkeypatch, release):
    async def steps(app, pilot):
        release(NEW)
        await pilot.press("f12")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(False)
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss(None)
        await pilot.pause(0.2)
        app.notice_update()
        await pilot.press("f12")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss(None)
    assert drive(tmp_path, monkeypatch, steps)[0] != restart.RESULT


def test_an_update_from_elsewhere_is_noticed_but_never_over_an_open_dialog(tmp_path, monkeypatch, release):
    async def steps(app, pilot):
        await pilot.press("f12")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        release(NEW)
        app.notice_update()
        await pilot.pause(0.3)
        assert isinstance(app.screen, Pick)
        app.screen.dismiss(None)
        assert await wait_for(pilot, lambda: len(app.screen_stack) == 1)
        app.notice_update()
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(False)
    drive(tmp_path, monkeypatch, steps)


@pytest.mark.parametrize("installs", [True, False])
def test_f9_update_ends_with_the_restart_even_when_it_says_up_to_date(tmp_path, monkeypatch, release, installs):
    """What the host did: the first run installs; the second says 'up to date' in the same old window."""
    async def steps(app, pilot):
        if not installs:
            release(NEW)
            app.restart_asked = "0.9.0+ibigs.41"      # he had already said no once: F9 asks again
        app.run_worker(__import__("oni_rcon.jobs_ui", fromlist=["x"]).updates_dialog(app))
        assert await wait_for(pilot, lambda: isinstance(app.screen, UpdatesPanel))
        app.screen.dismiss("console-update")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, UpdateProgress) and app.screen.done)
        if installs:
            release(NEW)
        app.screen.dismiss(0)
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        assert "RESTART" in app.screen.t
        app.screen.dismiss(True)
        await pilot.pause(0.3)
    assert drive(tmp_path, monkeypatch, steps)[0] == restart.RESULT


def test_a_current_window_is_never_asked(tmp_path, monkeypatch, release):
    async def steps(app, pilot):
        app.notice_update()
        await pilot.press("f12")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss(None)
    drive(tmp_path, monkeypatch, steps)


# -- finding song requests ------------------------------------------------------------------------------------------
def bots(tmp_path, monkeypatch, steps, **k):
    async def go(app, pilot):
        app.run_worker(app.lobby_bots())
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.is_mounted
                              and bool(app.screen.query("#bt-note")) and app.screen.query_one("#bt-note").is_mounted)
        await pilot.pause()
        await steps(app, pilot)
    return drive(tmp_path, monkeypatch, go, **k)[1]


def test_add_dj_bot_leads_to_song_requests_too(tmp_path, monkeypatch):
    async def steps(app, pilot):
        await pilot.press("a")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        assert [v for _l, v in app.screen.opts] == ["players", "host"]
        app.screen.dismiss("players")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Confirm))
        app.screen.dismiss(True)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen) and app.screen.message)
        await pilot.press("escape")
    assert "dj on h3-01 --json" in bots(tmp_path, monkeypatch, steps)


def test_your_own_songs_go_on_as_before(tmp_path, monkeypatch):
    async def steps(app, pilot):
        await pilot.press("a")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick))
        app.screen.dismiss("host")
        assert await wait_for(pilot, lambda: isinstance(app.screen, Pick) and "WHICH LOBBY" in app.screen.t)
        app.screen.dismiss(None)
        assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen))
        await pilot.press("escape")
    assert "dj on" not in bots(tmp_path, monkeypatch, steps)


LONG = ("Song requests are on for h3-01. Players type  !dj <song name or YouTube link>  in chat. !skip votes a song off, !songs "
        "shows what's next. The first time, the DJ takes a few minutes to arrive. Your bot DJ Nova is paused so two don't play at "
        "once; it comes back when you switch this off. Use music you have the right to play.")


@pytest.mark.parametrize("message", ["", LONG])
@pytest.mark.parametrize("state", [STATE, {**STATE, "bots": []}, {**STATE, "bots": [], "songs": []}], ids=["bot", "no bots", "empty"])
@pytest.mark.parametrize("size", [(80, 24), (100, 30), (160, 45)], ids=str)
def test_every_button_is_on_the_screen(tmp_path, monkeypatch, size, state, message):
    """16 Dec 2026: on a server with no bots and no songs the longer text pushed every button out of a small window."""
    monkeypatch.setattr(sys.modules[__name__], "fake_tool", lambda p: REAL_FAKE(p, state))

    async def steps(app, pilot):
        if message:
            app.screen.dismiss(None)
            await pilot.pause(0.2)
            app.push_screen(BotsScreen(state, 0, message, DJ))
            assert await wait_for(pilot, lambda: isinstance(app.screen, BotsScreen))
        await pilot.pause(0.2)
        s = app.screen
        assert s.query_one("#bt-bots").region.height >= 4
        drawn = "\n".join("".join(seg.text for seg in row) for row in app.screen._compositor.render_strips())
        labels = [str(b.label) for b in s.query(Button)]
        assert len(labels) == 9 and [x for x in labels if x not in drawn] == []     # what is drawn, not where it should be
        assert "SONG REQUESTS: off" in drawn
        await pilot.press("escape")
    bots(tmp_path, monkeypatch, steps, size=size)


def test_a_failed_check_is_said_not_hidden(tmp_path, monkeypatch):
    tool, log = fake_tool(tmp_path)
    tool.write_text(tool.read_text().replace(f"cat {tmp_path / 'dj.json'} 2>/dev/null || exit 2", "echo 'docker is not running'; exit 1"))
    monkeypatch.setattr(sys.modules[__name__], "fake_tool", lambda p: (tool, log))

    async def steps(app, pilot):
        line = str(app.screen.query_one("#bt-requests").render())
        assert "can't be checked" in line and "docker is not running" in line and not app.screen.query("#requests")
        await pilot.press("escape")
    bots(tmp_path, monkeypatch, steps)
