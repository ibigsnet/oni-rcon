"""Offer a console-only restart when the installed release changes."""
from __future__ import annotations

import os
from pathlib import Path

RESULT = "restart-oni"


def current_link() -> Path | None:
    path = os.environ.get("ONI_CURRENT_LINK") or os.environ.get("IBIGS_ONI_CURRENT")
    return Path(path) if path else None


def running_release() -> str:
    """The folder name of the release this program runs from ('' when it isn't an installed release)."""
    given = os.environ.get("IBIGS_ONI_RUNNING")     # tests
    if given is not None:
        return given
    parts = Path(__file__).resolve().parts
    return parts[parts.index("releases") + 1] if "releases" in parts[:-1] else ""


def restart_helper() -> str:
    path = os.environ.get("ONI_WRAPPER") or os.environ.get("IBIGS_ONI_WRAPPER", "")
    if path and Path(path).is_absolute() and Path(path).is_file() and os.access(path, os.X_OK):
        return path
    return ""


def newer_installed() -> str:
    """The installed release's version when this window runs another one, else ''."""
    link = current_link()
    if link is None or not restart_helper():
        return ""
    mine = running_release()
    try:
        installed = os.readlink(link).rstrip("/").rsplit("/", 1)[-1]
    except OSError:
        return ""
    return installed.rsplit("-", 1)[0] if mine and installed and installed != mine else ""


def again() -> None:
    """Reopen this terminal with the configured helper, checking once more before use."""
    wrapper = restart_helper()
    if not wrapper:
        raise FileNotFoundError("Set ONI_WRAPPER to an executable console helper.")
    # The helper marks what it starts, and refuses to start when it finds its own mark (its guard against a loop).
    env = {k: v for k, v in os.environ.items() if k not in ("IBIGS_ONI_WRAPPED", "IBIGS_ONI_TENANT", "ONI_MANAGED")}
    os.execve(wrapper, [wrapper, "--no-intro"], env)
