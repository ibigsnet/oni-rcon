"""No customer account, server or monitoring endpoint is needed to run the public console."""
import os
import subprocess
import sys
import urllib.request

import pytest

from oni_rcon import app, fleet, install, jobs, restart


@pytest.mark.parametrize("port", ["", "0", "-1", "65536", "other", "01/anything", "99?query", "8080@host"])
def test_management_rejects_invalid_port(monkeypatch, port):
    monkeypatch.setenv("ONI_FLEET_PORT", port)
    with pytest.raises(ValueError):
        fleet.management_url()


def test_management_stays_local(monkeypatch):
    monkeypatch.setenv("ONI_FLEET_PORT", "12345")
    assert fleet.management_url() == "http://127.0.0.1:12345"
    monkeypatch.delenv("ONI_FLEET_TOKEN_FILE", raising=False)
    with pytest.raises(ValueError, match="ONI_FLEET_TOKEN_FILE"):
        fleet.Fleet()


def test_missing_and_empty_credentials_are_rejected(tmp_path, monkeypatch):
    file = tmp_path / "empty"
    file.write_text("  \n")
    monkeypatch.setenv("ONI_FLEET_TOKEN_FILE", str(file))
    with pytest.raises(ValueError, match="empty"):
        fleet.Fleet()


def test_no_preconfigured_review_services():
    # The parent test process explicitly disables reviews. Also exercise a fresh install.
    env = {k: v for k, v in os.environ.items() if k not in ("ONI_FORGE_HOLDS_URL", "ONI_FORGE_REPORT_URL")}
    subprocess.run([sys.executable, "-c", "from oni_rcon import install; "
                    "assert not install.HOLDS_URL and not install.REPORT_URL"], env=env, check=True)


def test_review_is_optional_and_stays_offline(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("Unexpected outbound request")
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    assert not install.HOLDS_URL and not install.REPORT_URL
    assert install.held("abc", "1") is None
    install.report("abc", "1", "test", "example")


def test_portable_update_helpers(monkeypatch):
    monkeypatch.delenv("ONI_CURRENT_LINK", raising=False)
    monkeypatch.delenv("IBIGS_ONI_CURRENT", raising=False)
    assert restart.current_link() is None
    assert restart.newer_installed() == ""
    monkeypatch.setenv("ONI_CURRENT_LINK", "/example/releases/current")
    assert str(restart.current_link()) == "/example/releases/current"
    monkeypatch.delenv("ONI_GAME_UPDATER", raising=False)
    with pytest.raises(ValueError):
        jobs.helper_path("ONI_GAME_UPDATER")
    monkeypatch.setenv("ONI_GAME_UPDATER", "relative")
    with pytest.raises(ValueError):
        jobs.helper_path("ONI_GAME_UPDATER")
    monkeypatch.setenv("ONI_GAME_UPDATER", "/example/bin/update-game")
    assert jobs.helper_path("ONI_GAME_UPDATER") == "/example/bin/update-game"


def test_unconfigured_address_does_not_infer_host_layout(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "NAT_ENV", "")
    assert app.ibigs_nat_public() == ""
    invalid = tmp_path / "address"
    invalid.write_bytes(b"PUBLIC=\xff\n")
    assert app.ibigs_nat_public(str(invalid)) == ""


def test_managed_mode_preserves_the_existing_switch(monkeypatch):
    from oni_rcon.wizard import tenant
    for managed, legacy, expected in (("0", "0", False), ("1", "0", True), ("0", "1", True)):
        monkeypatch.setenv("ONI_MANAGED", managed)
        monkeypatch.setenv("IBIGS_ONI_TENANT", legacy)
        assert tenant() is expected
