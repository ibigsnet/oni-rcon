"""A lobby's own playlist, game by game (IBIGS 0.9.0+ibigs.37): sprint, how often each game comes up, lobby sizes,
teams and the other per-game settings, for one game or for all of them at once, plus adding, removing, moving and an
undo of the last change.

A paying host could not turn sprint on (3 Dec 2026): in a playlist sprint is each game's own setting, and one wrong
value makes the server refuse the whole playlist. So nothing here writes files. The IBIGS `oni` helper does every
change (`oni playlist show|set|set-all|add|remove|move|undo LOBBY`): it checks the change against the rules the
lobby's game version reads with, asks the running server too, backs the file up, writes it and says when it takes
effect. The settings each game offers, their ranges and which ones a game can't take all come from the helper's
answer (its one mapping table), so a later change in the game's playlist format changes the helper, not this screen.
What a person reads here never names a file or a key."""
from __future__ import annotations

from rich.text import Text
from textual import events, on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.widgets import Button, DataTable, Input, Label, Select, Static

from . import fuzzy
from .app import Dialog
from .art import AMBER, CYAN, DIM, GOLD, GREEN, RED, WHITE
from .safety import clean

KEEP = "__keep__"  # "leave each game as it is" in the ALL GAMES dialog


class Slider(Static, can_focus=True):
    """A number within its range, moved with ← → (or − +, Home, End) or a click on either half; drawn as a bar.
    value None (ALL GAMES only) means "leave each game as it is" until it's moved."""
    BINDINGS = [Binding("left,minus", "step(-1)", show=False), Binding("right,plus,equals_sign", "step(1)", show=False),
                Binding("home", "edge(-1)", show=False), Binding("end", "edge(1)", show=False)]

    class Changed(Message):
        def __init__(self, slider: "Slider") -> None:
            super().__init__()
            self.slider = slider

    def __init__(self, value, lo: float, hi: float, step: float, unit: str = "", start=None, **kw):
        super().__init__("", **kw)
        self.value, self.lo, self.hi, self.step_by, self.unit = value, lo, hi, step or 1, unit
        self.start = start if start is not None else lo

    def on_mount(self) -> None:
        self.paint()

    def text(self) -> str:
        if self.value is None:
            return "leave each game as it is"
        v = self.value
        return f"{int(v) if float(v).is_integer() else v}{self.unit}"

    def paint(self) -> None:
        room = self.size.width or 60
        value = f"{self.text():^{10 if self.value is not None else 26}}"
        ends = f"  {self.lo:g} to {self.hi:g}{self.unit}"
        width = max(6, min(20, room - len(value) - 6 - (len(ends) if room >= 50 else 0)))
        if self.value is None:
            bar = "░" * width
        else:
            filled = round(width * (float(self.value) - self.lo) / ((self.hi - self.lo) or 1))
            bar = "█" * filled + "░" * (width - filled)
        self.update(Text.assemble(("◀ ", CYAN), (value, WHITE), (" ▶ ", CYAN), (bar, GOLD),
                                  (ends if room >= 50 else "", DIM)))

    def on_resize(self) -> None:
        self.paint()

    def set(self, value) -> None:
        value = min(self.hi, max(self.lo, value))
        if value != self.value:
            self.value = int(value) if float(value).is_integer() else round(value, 2)
            self.paint()
            self.post_message(self.Changed(self))

    def action_step(self, by: int) -> None:
        self.set(self.start if self.value is None else float(self.value) + by * self.step_by)

    def action_edge(self, end: int) -> None:
        self.set(self.hi if end > 0 else self.lo)

    def on_click(self, event: events.Click) -> None:
        self.focus()
        self.action_step(-1 if event.x < 2 + (10 if self.value is not None else 26) // 2 else 1)


def _choices(f: dict, all_mode: bool) -> list:
    if f["kind"] == "tri":
        opts = [(f"The game type's own", "default"), (f.get("on", "On"), "on"), (f.get("off", "Off"), "off")]
    else:
        opts = [(label, value) for value, label in f["choices"]]
    return ([("Leave each game as it is", KEEP)] if all_mode else []) + opts


class GameSettings(Dialog):
    """One game's settings (games = [that game]) or the settings for every game (all_mode). Only what the game (or,
    for all games, at least one of them) can take is shown; a switched-off setting hides the ones that belong to it.
    Dismisses with {"changes": {setting: value}, "all": bool}, or None."""
    BINDINGS = [Binding("escape", "dismiss(None)", show=False), Binding("ctrl+s", "save", "Save", priority=True)]

    def __init__(self, title: str, fields: list, games: list, all_mode: bool = False, note: str = ""):
        super().__init__()
        self.t, self.fields, self.games, self.all_mode, self.note = title, fields, games, all_mode, note
        first = games[0] if games else {"settings": {}, "locked": {}, "hidden": []}
        self.cur = {} if all_mode else dict(first["settings"])
        locked = [set(g.get("locked", {})) for g in games]
        # a setting is offered when the game (or, for all games, any game) can take it
        self.shown = [f for f in fields if any(f["word"] not in lk for lk in locked)
                      and (not all_mode or f["kind"] not in ("text",))
                      and (all_mode or f["word"] in first["settings"])]
        self.locked_note = sorted({why for g in games for why in g.get("locked", {}).values()})

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog playlists game-settings"):
            yield Static(Text(self.t), classes="dialog-title")
            if self.note:
                yield Static(Text(self.note, DIM), classes="dialog-body", id="gs-note")
            with VerticalScroll(id="gs-rows"):
                for f in self.shown:
                    with Horizontal(classes="gs-row", id=f"row-{f['word']}"):
                        yield Label(Text(f["label"]), classes="gs-label")
                        yield self.control(f)
            with Horizontal(classes="dialog-buttons pl-buttons"):
                if self.all_mode:
                    yield Button("APPLY TO ALL GAMES", id="all", variant="primary", compact=True)
                else:
                    yield Button("SAVE", id="save", variant="primary", compact=True)
                    yield Button("SAVE FOR ALL GAMES", id="all", compact=True)
                yield Button("CANCEL", id="no", compact=True)
            yield self.keys("Esc cancel", "Tab next", "← → move a slider", "Ctrl+S save")

    def control(self, f: dict):
        cid = f"gs-{f['word']}"
        value = self.cur.get(f["word"])
        if f["kind"] in ("choice", "tri"):
            opts = _choices(f, self.all_mode)
            start = KEEP if self.all_mode else (value if value in [o[1] for o in opts] else opts[0][1])
            return Select(opts, value=start, allow_blank=False, id=cid, compact=True)
        if f["kind"] in ("int", "float"):
            try:
                v = None if self.all_mode or value in (None, "") else float(value)
            except ValueError:
                v = None
            return Slider(v, f["lo"], f["hi"], f.get("step", 1), f.get("unit", ""), start=f.get("default"), id=cid)
        hint = {"range": "e.g. 8-16, 12+ or 4 (empty: any size)", "text": "empty: the game type's own name"}
        return Input(clean(str(value or "")), placeholder=hint.get(f["kind"], ""), id=cid, compact=True,
                     max_length=int(f.get("max", 0) or 0))

    def on_mount(self) -> None:
        self.reveal()
        first = self.query("Select, Slider, Input").first() if self.shown else None
        (first or self.query_one("#no")).focus()

    def value_of(self, word: str):
        w = self.query_one(f"#gs-{word}")
        if isinstance(w, Slider):
            return w.value
        return w.value

    def reveal(self) -> None:
        """A setting that belongs to a switched-off one is hidden, not greyed (sprint off hides its speed)."""
        for f in self.shown:
            if "needs" not in f:
                continue
            parent, values = f["needs"]
            if not self.query(f"#gs-{parent}"):
                show = self.all_mode or self.cur.get(parent) in values
            else:
                pv = self.value_of(parent)
                show = pv in values or (pv == KEEP and self.all_mode)
            self.query_one(f"#row-{f['word']}").display = show

    @on(Select.Changed)
    def _changed(self, e: Select.Changed) -> None:
        e.stop()
        self.reveal()

    def changes(self) -> dict:
        out = {}
        for f in self.shown:
            if not self.query_one(f"#row-{f['word']}").display:
                continue
            v = self.value_of(f["word"])
            if v is None or v == KEEP or (isinstance(v, str) and v is Select.BLANK):
                continue
            text = (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)).strip()
            if self.all_mode:
                if f["kind"] in ("range",) and not text:
                    continue
                out[f["word"]] = text
            elif text != str(self.cur.get(f["word"], "")):
                out[f["word"]] = text or "default"
        # a parent switched first: the helper takes its children out with it
        return out

    def action_save(self) -> None:
        self.finish(self.all_mode)

    def on_button_pressed(self, e: Button.Pressed) -> None:
        e.stop()
        if e.button.id == "no":
            self.dismiss(None)
        else:
            self.finish(e.button.id == "all")

    def finish(self, to_all: bool) -> None:
        got = self.changes()
        if to_all and not self.all_mode:
            # SAVE FOR ALL GAMES from one game's screen: what was changed here, for every game. A changed setting that
            # belongs to another (sprint speed) brings that one along as it stands here, so every game can take it.
            got.pop("name", None)
            for f in self.shown:
                if f["word"] in got and "needs" in f and f["needs"][0] not in got:
                    got[f["needs"][0]] = str(self.value_of(f["needs"][0]))
            got = {f["word"]: got[f["word"]] for f in self.shown if f["word"] in got}  # parents first
        if not got:
            self.notify("Nothing changed." + (" SAVE FOR ALL GAMES copies what you change here to every game."
                                              if to_all and not self.all_mode else ""), timeout=6)
            return
        self.dismiss({"changes": got, "all": to_all})


def badge_text(badges: list) -> Text:
    t = Text()
    for i, b in enumerate(badges):
        if i:
            t.append("  ")
        color = GREEN if b.startswith("Sprint") else AMBER if b.startswith("Weight") else RED if "off" in b \
            else CYAN
        t.append(clean(b), color)
    return t


class LobbyPlaylist(Dialog):
    """The games one lobby plays. Dismisses with (action, game index) or None."""
    BINDINGS = [Binding("escape", "dismiss(None)", show=False)]

    def __init__(self, state: dict, cursor: int = 0, message: str = ""):
        super().__init__()
        self.st, self.cursor, self.message = state, cursor, message
        self.rows: list[int] = []

    def compose(self) -> ComposeResult:
        st = self.st
        name = clean(str(st.get("name") or ""))
        with Vertical(classes="dialog playlists"):
            yield Static(Text.assemble(("PLAYLIST · ", ""), (clean(st["lobby"]), CYAN),
                                       ((f" · {name}" if name else ""), "")), classes="dialog-title")
            yield Input(placeholder="type to find a game: map, game type, sprint…", id="lp-filter", compact=True)
            yield DataTable(cursor_type="row", zebra_stripes=True, id="lp-games")
            yield Static("", id="lp-note")
            with Horizontal(classes="dialog-buttons pl-buttons"):
                yield Button("EDIT", id="edit", variant="primary", compact=True)
                yield Button("ALL GAMES…", id="all", variant="success", compact=True)
                yield Button("ADD", id="add", compact=True)
                yield Button("REMOVE", id="remove", variant="error", compact=True)
                yield Button("UP", id="up", compact=True)
                yield Button("DOWN", id="down", compact=True)
                yield Button("UNDO", id="undo", compact=True)
                yield Button("CLOSE", id="no", compact=True)
            yield self.keys("Enter edit · g all games · a add · Del remove · [ ] move · u undo · Esc close")

    def on_mount(self) -> None:
        t = self.query_one("#lp-games", DataTable)
        for key, label in (("n", "#"), ("map", "MAP"), ("game", "GAME TYPE"), ("set", "SETTINGS")):
            t.add_column(label, key=key)
        self.fill("")
        can = bool(self.st.get("can_edit"))
        for bid in ("edit", "all", "add", "remove", "up", "down"):
            self.query_one(f"#{bid}", Button).disabled = not can
        self.query_one("#undo", Button).disabled = not self.st.get("undo")
        lines = []
        if self.message:
            lines.append(Text(clean(self.message), GREEN if not self.message.startswith("!") else RED))
        if self.st.get("why"):
            lines.append(Text(clean(self.st["why"]), AMBER))
        for p in (self.st.get("problems") or [])[:3]:
            lines.append(Text("The server would refuse this playlist now: " + clean(p), RED))
        if self.st.get("shared_with"):
            lines.append(Text("This playlist is also played by " + ", ".join(map(clean, self.st["shared_with"]))
                              + ": changes apply there too.", AMBER))
        lines.append(Text(clean(str(self.st.get("when") or "")), DIM))
        self.query_one("#lp-note", Static).update(Text("\n").join(lines))
        t.focus()

    def fill(self, text: str) -> None:
        t = self.query_one("#lp-games", DataTable)
        t.clear()
        self.rows = []
        for i, g in enumerate(self.st.get("games") or []):
            title = clean(g.get("name") or g.get("game") or "")
            if text and not fuzzy.matches(text, g.get("map", ""), g.get("game", ""), g.get("name", ""),
                                          *g.get("badges", []), str(g.get("n", ""))):
                continue
            t.add_row(str(g["n"]), Text(clean(g.get("map") or ("co-op" if g.get("coop") else "?")), WHITE),
                      Text(title or ("co-op game" if g.get("coop") else "?"), WHITE), badge_text(g.get("badges", [])),
                      key=str(i))
            self.rows.append(i)
        if self.cursor in self.rows:
            t.move_cursor(row=self.rows.index(self.cursor))

    @on(Input.Changed, "#lp-filter")
    def _filter(self, e: Input.Changed) -> None:
        e.stop()
        self.fill(e.value)

    @on(Input.Submitted, "#lp-filter")
    def _to_list(self, e: Input.Submitted) -> None:
        e.stop()
        self.query_one("#lp-games").focus()

    @on(DataTable.RowSelected, "#lp-games")
    def _edit(self, e: DataTable.RowSelected) -> None:
        e.stop()
        self.act("edit")

    def selected(self) -> int | None:
        t = self.query_one("#lp-games", DataTable)
        return self.rows[t.cursor_row] if 0 <= t.cursor_row < len(self.rows) else None

    def on_key(self, event) -> None:
        if isinstance(self.focused, Input):
            return
        keys = {"g": "all", "a": "add", "delete": "remove", "left_square_bracket": "up",
                "right_square_bracket": "down", "u": "undo", "e": "edit"}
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
        if what == "undo" and not self.st.get("undo"):
            self.notify("There's no change of yours to undo here.", timeout=5)
            return
        if what not in ("undo",) and not self.st.get("can_edit"):
            self.notify(clean(self.st.get("why") or "This playlist can't be changed here."), severity="warning",
                        timeout=8)
            return
        i = self.selected()
        if what in ("edit", "remove", "up", "down") and i is None:
            self.notify("Pick a game first.", severity="warning")
            return
        self.dismiss((what, i if i is not None else len(self.st.get("games") or []) - 1))


def setting_note(state: dict, games: list) -> str:
    """The one sentence about world settings, only where it matters (a saved map), and why a setting is missing."""
    words = []
    if any(g.get("saved") for g in games):
        words.append(clean(state.get("world_note") or ""))
    missing = sorted({why for g in games for why in (g.get("locked") or {}).values()})
    if missing and len(games) == 1:
        words.append("Not shown for this game: " + "; ".join(clean(m) for m in missing[:2]) + ".")
    return " ".join(w for w in words if w)


PLAYLIST_GUIDE = ("F12 › PLAYLIST  ·  the games a lobby plays", [
    ("Open it", "F12 → Playlist, then pick the lobby. Every game it plays is listed with what's special about it "
                "(Sprint, Weight 2, Teams…). Type to find a game."),
    ("Change a game", "Enter (or EDIT) on a game: sprint (Off, Unlimited, Stamina, with its speed and how long it "
                      "lasts), how often it comes up, lobby sizes, teams, player size and more. A setting that is "
                      "switched off hides the ones that belong to it."),
    ("Every game at once", "ALL GAMES… (g) sets the same thing on every game: sprint on for all of them in one go. "
                           "SAVE FOR ALL GAMES on one game's screen does the same with what that screen shows."),
    ("Add, remove, move", "ADD (a) picks a map and a game type the server has; REMOVE (Del); UP / DOWN ([ ]) change "
                          "the order. UNDO (u) puts back what your last change replaced."),
    ("The vote", "How many games the end-of-game vote offers (2 to 7, or no vote) and whether it offers None of "
                 "the above are a lobby setting: F12 → Lobby settings (game 0.10.13 or newer)."),
    ("Safe by design", "Every change is checked before it's saved, the server is asked too, and nothing is saved "
                       "that it would refuse: you're told which game and why. It takes effect from the next vote; "
                       "players stay on."),
])
