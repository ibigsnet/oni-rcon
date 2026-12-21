"""Bots (IBIGS 0.9.0+ibigs.38): a DJ that plays music in a lobby's voice chat, first of the bots.

A paying host asked how to "connect a DJ bot". Project Reclaimer 0.10 has the bot program, but setting it up by hand
takes a download, a key, two settings edits and a command line. Here it's F12 → Bots → ADD DJ BOT: a lobby, a name,
the music. Nothing here writes files or runs the bot: the IBIGS `oni` helper does all of it (`oni bot list|songs|add|
play|stop|next|music|off|on|remove ... --json`): it carries the bot program that matches the lobby's game version,
runs each bot locked away in a box of its own that sees only its music, lets it into the lobby (backup, the server's
own answer, put back on a refusal) and tells this screen each bot's state. What a person reads here never names a
file, a setting's key or the program's internals."""
from __future__ import annotations

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Input, Static

from . import fuzzy
from .app import Dialog
from .art import AMBER, CYAN, DIM, GREEN, RED, WHITE
from .safety import clean

RIGHTS = "Use music you have the right to play."
HOW_TO_ADD_MUSIC = ("Songs are .wav files in the Music folder: drop them in the Upload folder (they move there by "
                    "themselves) or copy them into the Music folder over SFTP. A song can be up to 10 minutes "
                    "(100 MB).")
REQUESTS_WHAT = ("Players type  !dj <song name or YouTube link>  in chat and a DJ joins your lobby and plays it in voice "
                 "chat. It keeps a queue, players can vote a song off with !skip, and it leaves when the lobby is empty.")


def requests_line(dj: dict | None) -> Text | None:
    """Song requests in one line for the top of the screen; None when this server's helper is too old to have them."""
    if not dj:
        return None
    if dj.get("error"):
        return Text.assemble(("SONG REQUESTS: can't be checked right now. ", AMBER), (clean(str(dj["error"])), DIM))
    rows = [r for r in dj.get("lobbies") or [] if r.get("on")]
    if not rows:
        return Text.assemble(("SONG REQUESTS: off. ", AMBER), ("Let players queue songs with !dj: press r.", WHITE))
    t = Text.assemble(("SONG REQUESTS: on. ", GREEN))
    for i, r in enumerate(rows):
        t.append(("  ·  " if i else "") + clean(str(r.get("lobby", ""))) + ": ", WHITE)
        t.append(clean(str(r.get("state_text", ""))), GREEN if r.get("state_text") == "playing" else CYAN)
    if "kicks" in dj:
        t.append("  ·  auto-kick: " + ("on" if dj["kicks"] else "off"), AMBER if dj["kicks"] else DIM)
    return t


def has_kicks(dj: dict | None) -> bool:
    """Song requests are on and this server's helper lets the host say whether its DJ kicks by itself (ibigs.44)."""
    return bool(dj and not dj.get("error") and dj.get("on") and "kicks" in dj)


STATE_COLOR = {"playing": GREEN, "stopped": CYAN, "finished": CYAN, "joining": AMBER, "starting": AMBER,
               "unreachable": RED, "error": RED, "off": DIM}


def minutes(seconds) -> str:
    try:
        s = int(float(seconds))
    except (TypeError, ValueError):
        return ""
    return f"{s // 60}:{s % 60:02d}"


def music_choices(songs: list) -> list:
    """(label, value) for the music picker: the whole folder (shuffled or in order), then each song the bot can play;
    a song it can't play is listed with why, and can't be picked."""
    good = [s for s in songs if not s.get("why")]
    out = []
    if good:
        out += [(Text.assemble(("♪ The whole Music folder, shuffled", WHITE), (f"   {len(good)} songs", DIM)),
                 "all-shuffle"),
                (Text.assemble(("♪ The whole Music folder, in order", WHITE), (f"   {len(good)} songs", DIM)),
                 "all-order")]
    for s in songs:
        name = clean(str(s.get("file", "")))
        if s.get("why"):
            out.append((Text.assemble((name, DIM), (f"   can't be played: {clean(s['why'])}", RED)),
                        "bad:" + str(s.get("file", ""))))
        else:
            out.append((Text.assemble((name, WHITE), (f"   {minutes(s.get('seconds'))}", DIM)),
                        "song:" + str(s.get("file", ""))))
    return out


def music_args(choice: str, loop: bool) -> list:
    """The helper's --music arguments for a picked music choice."""
    if choice in ("all-shuffle", "all-order"):
        return ["--music", "all", *(["--shuffle"] if choice == "all-shuffle" else []), *(["--loop"] if loop else [])]
    return ["--music", choice.split(":", 1)[1], *(["--loop"] if loop else [])]


class BotsScreen(Dialog):
    """Song requests (one click), and every bot on this server with its state; dismisses with (action, bot row or
    None) or None."""
    BINDINGS = [Binding("escape", "dismiss(None)", show=False)]
    ACTIONS = ("add", "play", "stop", "next", "music", "power", "remove")

    def __init__(self, state: dict, cursor: int = 0, message: str = "", dj: dict | None = None):
        super().__init__()
        self.st, self.cursor, self.message, self.dj = state, cursor, message, dj
        self.rows: list[int] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog playlists bots"):
            yield Static(Text.assemble(("BOTS · ", ""), ("a DJ for your lobby's voice chat", CYAN)),
                         classes="dialog-title")
            if self.dj:
                yield Static(requests_line(self.dj), id="bt-requests")
            yield Input(placeholder="type to find a bot: lobby, name, song…", id="bt-filter", compact=True)
            yield DataTable(cursor_type="row", zebra_stripes=True, id="bt-bots")
            yield Static("", id="bt-note")
            with Horizontal(classes="dialog-buttons pl-buttons"):
                if self.dj and not self.dj.get("error"):
                    yield Button("TURN OFF SONG REQUESTS" if self.dj.get("on") else "TURN ON SONG REQUESTS",
                                 id="requests", variant="success", compact=True)
                if has_kicks(self.dj):
                    yield Button("AUTO-KICK: ON" if self.dj["kicks"] else "AUTO-KICK: OFF", id="autokick", compact=True)
                yield Button("ADD DJ BOT", id="add", variant="success", compact=True)
                yield Button("CLOSE", id="no", compact=True)
            with Horizontal(classes="dialog-buttons pl-buttons bt-row2"):      # two rows: one is too wide for 80 columns
                yield Button("PLAY", id="play", variant="primary", compact=True)
                yield Button("STOP", id="stop", compact=True)
                yield Button("NEXT SONG", id="next", compact=True)
                yield Button("CHANGE MUSIC", id="music", compact=True)
                yield Button("TURN OFF", id="power", compact=True)
                yield Button("REMOVE", id="remove", variant="error", compact=True)
            yield self.keys(("r song requests · " if self.dj and not self.dj.get("error") else "") + ("k auto-kick · " if has_kicks(self.dj) else "") + "a add · p play · s stop · n next song · m music · o off/on · Del remove · Esc close")

    def on_mount(self) -> None:
        t = self.query_one("#bt-bots", DataTable)
        for key, label in (("lobby", "LOBBY"), ("name", "BOT"), ("state", "STATE"), ("music", "MUSIC")):
            t.add_column(label, key=key)
        self.fill("")
        lines = []
        if self.message:
            bad = self.message.startswith("!")
            lines.append(Text(clean(self.message.lstrip("!")), RED if bad else GREEN))
        requests = bool(self.dj and not self.dj.get("error"))
        if not self.st.get("bots") and requests:
            if not self.dj.get("on"):
                lines.append(Text("No bots yet. Let players pick the songs (r), or add a DJ that plays yours (a).", WHITE))
        elif not self.st.get("bots"):
            lines.append(Text("No bots yet. ADD DJ BOT (a) puts one in a lobby: players hear its music in voice "
                              "chat and see it marked [BOT].", WHITE))
        if not requests and not any(not s.get("why") for s in self.st.get("songs") or []):  # else ADD DJ BOT says it
            lines.append(Text(HOW_TO_ADD_MUSIC, AMBER))
        lines.append(Text(RIGHTS, DIM))
        self.query_one("#bt-note", Static).update(Text("\n").join(lines))
        self.update_buttons()
        t.focus()

    def on_resize(self) -> None:
        """A small window keeps every button: the line of keys goes first (the buttons say the same)."""
        for keys in self.query(".dialog-keys"):
            keys.display = self.size.height >= 30

    def fill(self, text: str) -> None:
        t = self.query_one("#bt-bots", DataTable)
        t.clear()
        self.rows = []
        for i, b in enumerate(self.st.get("bots") or []):
            if text and not fuzzy.matches(text, b.get("lobby", ""), b.get("name", ""), b.get("song", ""),
                                          b.get("state_text", ""), b.get("music_text", "")):
                continue
            state = b.get("state", "")
            words = clean(str(b.get("state_text") or state))
            if state == "playing" and b.get("song"):
                words = f"playing {clean(str(b['song']))}"
            listeners = b.get("listeners")
            if state == "playing" and isinstance(listeners, int):
                words += f"  ({listeners} {'player' if listeners == 1 else 'players'} on)"
            t.add_row(Text(clean(str(b.get("lobby", ""))), WHITE), Text(clean(str(b.get("name", ""))), WHITE),
                      Text(words, STATE_COLOR.get(state, WHITE)), Text(clean(str(b.get("music_text", ""))), DIM),
                      key=str(i))
            self.rows.append(i)
        if self.cursor in self.rows:
            t.move_cursor(row=self.rows.index(self.cursor))

    def selected(self) -> dict | None:
        t = self.query_one("#bt-bots", DataTable)
        if 0 <= t.cursor_row < len(self.rows):
            return (self.st.get("bots") or [])[self.rows[t.cursor_row]]
        return None

    def update_buttons(self) -> None:
        b = self.selected()
        on_ = bool(b and b.get("enabled", True))
        for bid in ("play", "stop", "next", "music"):
            self.query_one(f"#{bid}", Button).disabled = not on_
        self.query_one("#next", Button).disabled = not (on_ and b.get("music") == "all")
        self.query_one("#remove", Button).disabled = b is None
        power = self.query_one("#power", Button)
        power.disabled = b is None
        power.label = "TURN ON" if b is not None and not b.get("enabled", True) else "TURN OFF"

    @on(DataTable.RowHighlighted, "#bt-bots")
    def _moved(self, e: DataTable.RowHighlighted) -> None:
        e.stop()
        self.update_buttons()

    @on(Input.Changed, "#bt-filter")
    def _filter(self, e: Input.Changed) -> None:
        e.stop()
        self.fill(e.value)
        self.update_buttons()

    @on(Input.Submitted, "#bt-filter")
    def _to_list(self, e: Input.Submitted) -> None:
        e.stop()
        self.query_one("#bt-bots").focus()

    def on_key(self, event) -> None:
        if isinstance(self.focused, Input):
            return
        keys = {**({"r": "requests"} if self.dj and not self.dj.get("error") else {}), **({"k": "autokick"} if has_kicks(self.dj) else {}), "a": "add", "p": "play", "s": "stop", "n": "next", "m": "music", "o": "power", "delete": "remove"}
        if event.key in keys:
            event.stop()
            self.act(keys[event.key])

    def on_button_pressed(self, e: Button.Pressed) -> None:
        e.stop()
        self.act(e.button.id)

    def act(self, what: str) -> None:
        if what == "no":
            self.dismiss(None)
            return
        if what in ("add", "requests", "autokick"):
            self.dismiss((what, None))
            return
        b = self.selected()
        if b is None:
            self.notify("Pick a bot first.", severity="warning")
            return
        if what != "power" and what != "remove" and not b.get("enabled", True):
            self.notify("This bot is switched off: TURN ON (o) first.", severity="warning")
            return
        if what == "next" and b.get("music") != "all":
            self.notify("NEXT SONG is for a bot that plays the whole Music folder.", severity="warning")
            return
        self.cursor = self.rows[self.query_one("#bt-bots", DataTable).cursor_row]
        self.dismiss((what, b))


BOTS_GUIDE = ("F12 › BOTS  ·  a DJ for a lobby's voice chat", [
    ("Song requests", "F12 → Bots → TURN ON SONG REQUESTS (r). " + REQUESTS_WHAT + " Staff: !skipnovote skips at once, "
                      "!disabledj and !enabledj turn it off and on for the lobby. AUTO-KICK (k) is off unless you "
                      "turn it on: then the DJ removes players whose songs or skip votes the lobby overwhelmingly "
                      "rejects. While it's on, a DJ bot of yours in "
                      "that lobby is paused, and comes back when you turn it off."),
    ("Add a DJ", "F12 → Bots → ADD DJ BOT, then You do: your own .wav songs: pick the lobby, give the bot a name (up to 15 letters or numbers) and "
                 "pick its music: one song or the whole Music folder, shuffled or in order, on a loop or once. It "
                 "joins at once; players hear it in voice chat and see it marked [BOT]. It takes no player slot."),
    ("Music", "Songs are .wav files in the Music folder: drop them in the Upload folder and they move there by "
              "themselves, or copy them in over SFTP. Up to 10 minutes (100 MB) a song. " + RIGHTS),
    ("Control it", "PLAY (p), STOP (s), NEXT SONG (n), CHANGE MUSIC (m). TURN OFF (o) takes it out of the lobby and "
                   "it stays out, even after a restart, until you turn it on. REMOVE (Del) takes it away for good."),
    ("Safe by design", "Each bot runs locked away in a box of its own: it sees only the Music folder, can't reach the "
                       "internet, your other files or your lobby's settings, and comes back by itself after a "
                       "restart. A lobby takes up to 8 bots; a game version too old for bots is said plainly."),
])
