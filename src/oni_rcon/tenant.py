"""Customer console: direct RCON for the lobbies discovered inside this customer's VM."""
import asyncio
import json
import os
import subprocess

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Select, Static

from .app import OniApp, Confirm, Dialog, Form, Pick, GUIDE
from .art import AMBER, DIM, WHITE
from .bots_ui import BOTS_GUIDE
from .lobby_playlist_ui import PLAYLIST_GUIDE
from .safety import clean

# The local helper implements lifecycle actions. The console confirms each request.
POWER_TIMEOUT = 900


def clean_block(text: str) -> str:
    """A helper's output for a dialog: colours and control characters out, line breaks kept."""
    import re
    text = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', text or '')
    return '\n'.join(clean(ln) for ln in text.strip().splitlines())[-6000:]


def players_of(lob):
    if not lob.get('running'):
        return '-'
    if lob.get('players') is None:
        return '-' if lob.get('phase') in ('waiting', 'starting') else '?'
    return f"{len(lob['players'])}/{lob.get('max') or '?'}"


def busy(lob):
    return bool(lob.get('running')) and (lob.get('players') is None or bool(lob.get('players')))


def table(lobs):
    t = Text()
    t.append(f"{'LOBBY':<8} {'STATE':<9} {'PLAYERS':<8} NAME IN THE SERVER LIST\n", style='bold')
    for lob in lobs:
        t.append(f"{clean(lob['service']):<8} ")
        phase = lob.get('phase') or ''
        label = {'waiting': 'WAITING', 'starting': 'STARTING'}.get(phase, 'RUNNING') if lob.get('running') else 'STOPPED'
        t.append(f"{label:<9} ", style={'WAITING': 'bold red', 'STARTING': 'bold cyan', 'RUNNING': 'bold green'}
                 .get(label, 'yellow'))
        t.append(f"{players_of(lob):<8} ", style='bold red' if busy(lob) else '')
        t.append(clean(str(lob.get('name', ''))) + '\n')
        # 2026-10-15: a game server that never reported in used to read RUNNING ? for hours
        if phase == 'waiting':
            t.append(f"         └ waiting on: {clean(str(lob.get('why') or 'its start-up check'))}. "
                     "It retries every 15 s; RESTART shows the full message.\n", style='red')
        elif phase == 'starting':
            t.append("         └ starting up: usually 1-3 minutes, longer right after an update.\n", style='dim')
    return t


class PowerPanel(Dialog):
    """Pick ALL or one lobby, then STOP / START / RESTART, or ADD / REMOVE a lobby. Returns (action, [services]) or
    None. select: the lobby picked when it opens (a new one, say); note: a line shown above the picker."""
    # Keys so nobody has to count Tab presses: 0 = all lobbies, 1-9 = that lobby; S start, R restart, X stop, A add.
    BINDINGS = [Binding('escape', 'dismiss(None)', show=False),
                Binding('left', 'app.focus_previous', show=False), Binding('right', 'app.focus_next', show=False),
                *[Binding(str(n), f'pick({n})', show=False, priority=True) for n in range(10)],
                Binding('s', "act('start')", show=False, priority=True),
                Binding('r', "act('restart')", show=False, priority=True),
                Binding('x', "act('stop')", show=False, priority=True),
                Binding('a', "act('add')", show=False, priority=True),
                Binding('d', "act('remove')", show=False, priority=True)]

    def __init__(self, lobs, removed=None, select=None, note=''):
        super().__init__()
        self.lobs, self.removed, self.note = lobs, removed or [], note
        services = [l['service'] for l in lobs]
        self.first = select if select in services else (services[0] if services else '*')

    def action_pick(self, n: int) -> None:
        sel = self.query_one('#power-target', Select)
        if n == 0:
            sel.value = '*'
        elif n <= len(self.lobs):
            sel.value = self.lobs[n - 1]['service']
        else:
            return
        if sel.expanded:
            sel.expanded = False
        sel.focus()

    def action_act(self, what: str) -> None:
        for b in self.query(f'#{what}').results(Button):
            b.press()

    def compose(self) -> ComposeResult:
        with Vertical(classes='dialog power'):
            yield Static(Text('START / STOP SERVERS'), classes='dialog-title')
            # 2026-10-15: six lobbies plus their STARTING/WAITING lines outgrow a small window: this part scrolls
            with VerticalScroll(classes='dialog-body power-lobbies'):
                yield Static(table(self.lobs))
            options = [(f'0  ALL SERVERS ({len(self.lobs)})', '*')] + \
                      [(f"{i if i < 10 else ' '}  {clean(l['service'])}  {clean(str(l.get('name', '')))}", l['service'])
                       for i, l in enumerate(self.lobs, 1)]
            if self.note:
                yield Static(Text(self.note, 'bold green'), id='power-note')
            # The first lobby, not ALL: ALL + START woke every spare lobby on the first customer's server.
            yield Select(options, allow_blank=False, value=self.first, id='power-target')
            with Horizontal(classes='dialog-buttons'):
                yield Button('CLOSE', id='no')
                yield Button('START  S', id='start', variant='success')
                yield Button('RESTART  R', id='restart', variant='warning')
                yield Button('STOP  X', id='stop', variant='error')
            # 2026-10-15: lobbies nobody uses can go (kept 7 days), and come back. 2026-12-02: and new ones are added
            # here (a customer couldn't find how): the button always shows, and says why when the plan is full.
            with Horizontal(classes='dialog-buttons'):
                yield Button('ADD LOBBY  A', id='add', variant='success')
                yield Button('REMOVE LOBBY  D', id='remove', variant='error')
                if self.removed:
                    yield Button(f'RESTORE LOBBY ({len(self.removed)})', id='restore', variant='primary')
            yield self.keys('0-9 pick a lobby', 'S start · R restart · X stop · A add · D remove', '← → or Tab move',
                            'Esc close', 'players are always shown before anything happens')

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one('#power-target').focus()

    def on_button_pressed(self, e: Button.Pressed) -> None:
        e.stop()
        if e.button.id == 'no':
            self.dismiss(None)
            return
        if e.button.id in ('restore', 'add'):
            self.dismiss((e.button.id, []))
            return
        target = self.query_one('#power-target', Select).value
        chosen = [l['service'] for l in self.lobs] if target == '*' else [target]
        self.dismiss((e.button.id, chosen))


class Notice(Dialog):
    """Plain text to read (what a start/restart or a Workshop install said), with a CLOSE button."""
    BINDINGS = [Binding('escape', 'dismiss(None)', show=False), Binding('enter', 'dismiss(None)', show=False)]

    def __init__(self, title: str, body: str, warn: bool = False):
        super().__init__()
        self.t, self.body, self.warn = title, body, warn

    def compose(self) -> ComposeResult:
        with Vertical(classes='dialog danger' if self.warn else 'dialog'):
            yield Static(Text(self.t), classes='dialog-title')
            with VerticalScroll(classes='notice-body'):
                yield Static(Text(self.body), classes='dialog-body')
            with Horizontal(classes='dialog-buttons'):
                yield Button('CLOSE', id='no', variant='primary')
            yield self.keys('Enter or Esc close')

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one('#no').focus()

    def on_button_pressed(self, e: Button.Pressed) -> None:
        e.stop()
        self.dismiss(None)


def checklist_text(items: list, share: list | None = None) -> tuple[str, bool]:
    """(text, everything done) for the getting-started checklist from `oni checklist --json`. share: (lobby, the
    address players join it at) for each lobby that has said one."""
    lines, nxt = [], None
    for i in items:
        lines.append(('  [x] ' if i.get('ok') else '  [ ] ') + clean(str(i.get('text', ''))))
        if not i.get('ok') and nxt is None:
            nxt = clean(str(i.get('next', '')))
    if nxt:
        lines += ['', 'NEXT STEP:', '  ' + nxt]
    lines += ['', 'SHARE / JOIN ADDRESS (what players use; F3 shows it, c copies it):']
    lines += [f'  {clean(str(n))}:  {clean(str(a))}' for n, a in share or []] or ['  on F3 once a lobby is running']
    lines += ['', 'Add a lobby: F7 → ADD LOBBY (A)']
    lines += ['Change your games (sprint, how often each comes up, add or remove maps): F12 → Playlist']
    lines += ['Add a DJ bot that plays music in a lobby\'s voice chat: F12 → Bots']
    lines += ['More or fewer games on the end-of-game vote: F12 → Lobby settings']
    lines += ['', 'F12 opens this checklist again. See the operator guide in IBIGS.md for optional controls.']
    return '\n'.join(lines), nxt is None


# Server list visibility and Stats & EXP (0.9.0+ibigs.34): two choices on the lobby's SETTINGS screen. The oni helper
# writes them into the lobby's settings, checks the server's game version first (hiding needs 0.10.0, the Stats & EXP
# switch 0.10.11) and reads the server's own answer back. A helper too old to say anything about them shows neither.
TOGGLE_KEYS = ('listing', 'stats')
LISTING_CHOICES = [('Listed: anyone can find it in the server list', 'listed'),
                   ('Hidden from the server list (friends can still join by address)', 'hidden')]
STATS_CHOICES = [('On: players earn Stats & EXP here', 'on'), ('Off: Stats & EXP off for this server', 'off')]


def _current_first(choices: list, value: str) -> list:
    return sorted(choices, key=lambda c: c[1] != value)


def toggle_fields(cur: dict) -> list:
    """The two choice rows for `oni settings LOBBY --json`'s answer, each only when this server can take it."""
    out = []
    if cur.get('can_hide'):
        out.append(('listing', 'Server list', _current_first(LISTING_CHOICES,
                                                             'hidden' if cur.get('hidden') else 'listed')))
    if cur.get('can_stats'):
        out.append(('stats', 'Stats & EXP', _current_first(STATS_CHOICES,
                                                           'on' if cur.get('report_games', True) else 'off')))
    return out


def toggle_note(cur: dict) -> str:
    """A sentence for the settings note: what the two rows do, or why one isn't offered."""
    if 'can_hide' not in cur:
        return ''
    words = []
    if cur.get('can_hide') or cur.get('can_stats'):
        words.append(' A hidden server leaves the server list at once; players who have its address still join. '
                     'Stats & EXP changes count from the next game.')
    if cur.get('stats_off_for_machine'):
        words.append(' Stats & EXP are off for every server on this machine.')
    missing = [w for k, w in (('can_hide', 'hiding it from the server list'),
                              ('can_stats', 'switching Stats & EXP')) if not cur.get(k)]
    if missing and not (cur.get('stats_off_for_machine') and missing == ['switching Stats & EXP']):
        ver = clean(str(cur.get('game_version') or ''))
        words.append(f" This server's game version{(' (' + ver + ')') if ver else ''} doesn't offer "
                     f"{' or '.join(missing)}: update the game (F9) to get "
                     f"{'it' if len(missing) == 1 else 'them'}." if ver else
                     f" Start this server once (F7) to see {' and '.join(missing)}.")
    return ''.join(words)


def toggle_changes(cur: dict, got: dict) -> list:
    """The `oni settings` arguments for the two rows, only for a row whose choice changed."""
    out = []
    if got.get('listing') in ('listed', 'hidden') and (got['listing'] == 'hidden') != bool(cur.get('hidden')):
        out.append(f"hidden={'true' if got['listing'] == 'hidden' else 'false'}")
    if got.get('stats') in ('on', 'off') and (got['stats'] == 'on') != bool(cur.get('report_games', True)):
        out.append(f"report_games={got['stats']}")
    return out


# The end-of-game vote's size (Project Reclaimer 0.10.13+): how many games each vote offers (2 to 7, or no vote) and
# whether it offers None of the above, per lobby, on the same SETTINGS screen. The oni helper writes them into the
# lobby's own settings (`oni settings LOBBY vote_choices=N vote_veto=on|off`), checks the game version first and reads
# the server's answer back. A playlist that sets its own vote counts over the lobby's: the note names it. Players whose
# game is 0.10.12 or older can't vote on anything but 3 games with None of the above: the note says so, and saving such
# a vote asks first. A helper too old to know the vote shows neither row.
VOTE_KEYS = ('vote_choices', 'vote_veto')
VOTE_GAMES = [('3 games (the default)', '3'), ('2 games', '2'), ('4 games', '4'), ('5 games', '5'), ('6 games', '6'),
              ('7 games (the most)', '7'), ('No vote: the next game is picked at random, by weight', '0')]
VETO_CHOICES = [('On: players can turn down all the games (the default)', 'on'),
                ('Off: the vote always picks one of its games', 'off')]
OLDER_GAMES = ("Players whose game is 0.10.12 or older can vote only on 3 games with None of the above; on any other "
               "vote they see no vote and read the games in the chat.")


def vote_fields(cur: dict) -> list:
    """The vote's two choice rows for `oni settings LOBBY --json`'s answer, only when this server can take them."""
    if not cur.get('can_vote'):
        return []
    return [('vote_choices', 'Games on the end-of-game vote',
             _current_first(VOTE_GAMES, str(cur.get('vote_choices', 3)))),
            ('vote_veto', 'None of the above on the vote',
             _current_first(VETO_CHOICES, 'on' if cur.get('vote_veto', True) else 'off'))]


def playlist_vote_text(own: list) -> str:
    """What the lobby's playlist(s) set for the vote themselves, which counts over the rows here."""
    words = []
    for p in own or []:
        parts = []
        if 'vote_choices' in p:
            parts.append('no vote' if p['vote_choices'] == 0 else f"{p['vote_choices']} games")
        if 'vote_veto' in p:
            parts.append(f"None of the above {'on' if p['vote_veto'] else 'off'}")
        if parts:
            words.append(f" This lobby's playlist \"{clean(str(p.get('name') or p.get('file') or ''))}\" sets its own "
                         f"vote ({', '.join(parts)}): the playlist's own counts over the same rows here.")
    return ''.join(words)


def vote_note(cur: dict) -> str:
    """A sentence for the settings note: when the vote's rows apply and who can't vote, or why they aren't offered."""
    if 'can_vote' not in cur:
        return ''
    if not cur.get('can_vote'):
        ver = clean(str(cur.get('game_version') or ''))
        return (f" This server's game version ({ver}) can't change the end-of-game vote: update the game (F9) to "
                "choose 2 to 7 games or no vote." if ver else
                " Start this server once (F7) to see the end-of-game vote's settings.")
    return (" The vote's settings change from the next vote. " + OLDER_GAMES
            + playlist_vote_text(cur.get('playlist_vote')))


def vote_changes(cur: dict, got: dict) -> list:
    """The `oni settings` arguments for the vote's rows, only for a row whose choice changed."""
    out = []
    if got.get('vote_choices') and got['vote_choices'] != str(cur.get('vote_choices', 3)):
        out.append(f"vote_choices={got['vote_choices']}")
    if got.get('vote_veto') and (got['vote_veto'] == 'on') != bool(cur.get('vote_veto', True)):
        out.append(f"vote_veto={got['vote_veto']}")
    return out


def vote_warning(cur: dict, got: dict) -> str:
    """What to say before saving a vote that players on older games can't use ('' when everyone can vote on it)."""
    if not vote_changes(cur, got):
        return ''
    games = int(got.get('vote_choices') or cur.get('vote_choices', 3))
    veto = (got.get('vote_veto') or ('on' if cur.get('vote_veto', True) else 'off')) == 'on'
    if games == 0 or (games == 3 and veto):
        return ''
    shape = f'{games} games' + ('' if veto else ' without None of the above')
    return (f"Players whose game is 0.10.12 or older can't vote on {shape}: they see no vote and read its games in "
            "the chat. Players on 0.10.13 or newer vote as usual.\n\nOnly 3 games with None of the above works for "
            "every player.")


# The F1 help's page on F7 (customer consoles only)
POWER_GUIDE = ('F7  START / STOP  ·  your lobbies', [
    ('Start / stop', 'F7 lists your lobbies. Pick one (or 0 for all), then START (S), RESTART (R) or STOP (X). Anyone '
                     'playing is shown first, and you confirm before they are disconnected.'),
    ('Add a lobby', 'F7 → ADD LOBBY (A): a new lobby with its own settings and its own address, started for you once '
                    'Halo 3 is installed. If your plan has no room for another one, it says so and what you can do.'),
    ('Remove', 'F7 → REMOVE LOBBY (D) takes a lobby you don\'t use out of your list. It is kept 7 days: RESTORE '
               'brings it back as it was.'),
])


def add_answer(out: str) -> dict | None:
    """The helper's answer for `oni add` (its last JSON line: a stray line after it is skipped), or None (an older
    helper that doesn't know the command)."""
    for line in reversed((out or '').strip().splitlines()):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get('state'):
            return r
    return None


class TenantApp(OniApp):
    TITLE = 'IBIGS Server Console'
    GUIDE = [*GUIDE[:1], POWER_GUIDE, PLAYLIST_GUIDE, BOTS_GUIDE, *GUIDE[1:]]
    PLUGINS_KEY, PLUGINS_TAB = '', False  # customer consoles don't run plug-ins; F8 is AUTOMATION here
    SHARE_SHOWN = True  # the address to give players shows from the start; x hides it (and player IPs) for a stream
    BINDINGS = [*[b for b in OniApp.BINDINGS if b.key != 'f8'], Binding('ctrl+f', 'goto', 'Find server', priority=True),
                Binding('f7', 'power', 'Start/Stop', priority=True),
                Binding('f8', 'jobs', 'Automation', priority=True), Binding('f9', 'updates', 'Updates', priority=True),
                Binding('f12', 'settings_menu', 'Settings & mods', priority=True),
                Binding('e', 'give_role', 'Give role', show=False)]

    def welcome(self):
        super().welcome()
        self.notify('Managing this VM’s lobbies. F7 starts or stops servers; F3 PLAYLISTS deploys playlists. F8 '
                    'AUTOMATION: rules (sprees, !admin, server alerts), schedules, roles, votes and Discord. On F1, e '
                    'gives the selected player a role. F6 opens ReclaimerForge. F12: settings, your games (sprint, '
                    'add or remove maps), a DJ bot for voice chat and Workshop mods.',
                    title='IBIGS', timeout=10)
        self.run_worker(self.first_run_checklist(), exclusive=False, group='checklist')

    def on_mount(self) -> None:
        super().on_mount()
        self.restart_asked = ''
        self.set_interval(20, self.notice_update)

    def notice_update(self) -> None:
        """An update that arrived while this window was open (F9, another window, the nightly run): asked about once,
        and only while nothing else is open on the screen."""
        from .restart import newer_installed
        new = newer_installed()
        if new and new != self.restart_asked and len(self.screen_stack) == 1:
            self.restart_asked = new
            self.run_worker(self.offer_restart(), group='dialog', exclusive=False)

    async def offer_restart(self, asked: bool = False) -> bool:
        """This window still runs the old version: say so, and start it again on the new one if they want."""
        from .restart import RESULT, newer_installed
        new = newer_installed()
        if not new:
            return False
        self.restart_asked = new
        if await self.push_screen_wait(Confirm(
                'ONI IS UPDATED: RESTART THIS WINDOW', f'Version {clean(new)} is installed, but this window is still the old '
                'version, so new features are missing from it.\n\nRestarting takes a few seconds. Your lobbies keep running and '
                'players notice nothing.', verb='RESTART', danger=False)):
            self.exit(RESULT)
            return True
        self.notify('This window stays on the old version until you close it (Ctrl+Q) and open it again.', title='Update',
                    severity='warning', timeout=12)
        return False

    def offline_hint(self, st) -> str:
        return (f"{st.label} isn't running or isn't answering yet, so these buttons are off. "
                "Start it with F7 (or wait a minute if you just did); the buttons wake up once it's running.")

    def compose_stations(self) -> ComposeResult:
        yield from super().compose_stations()
        yield Button('⏻ START / STOP SERVERS  F7', id='power-btn', compact=True, variant='warning')
        yield Button('AUTOMATION  F8', id='jobs-btn', compact=True)
        yield Button('UPDATES  F9', id='updates-btn', compact=True)
        yield Button('SETTINGS & MODS  F12', id='settings-btn', compact=True)

    def sidebar_room(self):
        room, need, card = super().sidebar_room()
        return room - 5, need, card  # Four compact controls and their top margin.

    @work(exclusive=True, group='dialog')
    async def action_add_server(self) -> None:
        """"Add a server" here is for a server on ANOTHER machine: a customer opened it wanting a new lobby (3 Dec
        2026). Ask which one is meant; a new lobby goes to F7 → ADD LOBBY."""
        what = await self.push_screen_wait(Pick('ADD A SERVER OR A LOBBY?', [
            ('Add a lobby on this server (F7 → ADD LOBBY)', 'lobby'),
            ('Connect to a Halo 3 server on another machine (closes the console while you set it up)', 'other')]))
        if what == 'lobby':
            await self.power_flow()
        elif what == 'other':
            self.exit('setup')

    @on(Button.Pressed, '#settings-btn')
    def _settings_button(self, e: Button.Pressed) -> None:
        e.stop()
        self.action_settings_menu()

    async def first_run_checklist(self, always: bool = False) -> None:
        """Shown at start until the basics are done (installed, running, answering, named); F12 shows it any time."""
        if not self.playlist_tool():
            return
        rc, out = await self.tool_run('checklist', '--json', timeout=60)
        try:
            items = json.loads(out.strip().splitlines()[-1]) if rc == 0 else None
        except (ValueError, IndexError):
            items = None
        if not items:
            return
        text, done = checklist_text(items, [(st.label, a) for st in self.stations
                                            for a in [self.share(st)[0]] if a and not self.share_hidden])
        if always or not done:
            await self.push_screen_wait(Notice('GETTING STARTED', text))

    @work(exclusive=True, group='dialog')
    async def action_settings_menu(self) -> None:
        from .restart import newer_installed     # an old window: what they look for may only be in the new version
        new = newer_installed()
        if new and new != self.restart_asked and await self.offer_restart():
            return
        what = await self.push_screen_wait(Pick('SETTINGS & MODS', [
            ('Lobby settings: name, player limit, map, game type, server list, Stats & EXP, the vote', 'settings'),
            ('Playlist: the games a lobby plays (sprint, how often each comes up, add or remove)', 'playlist'),
            ('Bots: song requests (!dj), and a DJ that plays your music in voice chat', 'bots'),
            ('Install a Workshop mod (Steam link)', 'workshop'),
            ('Installed Workshop mods', 'mods'),
            ('Getting-started checklist', 'checklist')]))
        if what == 'settings':
            await self.lobby_settings()
        elif what == 'playlist':
            await self.lobby_playlist()
        elif what == 'bots':
            await self.lobby_bots()
        elif what == 'workshop':
            await self.workshop_install()
        elif what == 'mods':
            rc, out = await self.tool_run('workshop', 'list', timeout=60)
            await self.push_screen_wait(Notice('WORKSHOP MODS', clean_block(out) or 'None installed yet.'))
        elif what == 'checklist':
            await self.first_run_checklist(always=True)

    async def lobby_settings(self) -> None:
        names = await self.lobby_names()
        if not names:
            self.notify('Could not read your lobbies.', title='Settings', severity='warning', timeout=8)
            return
        lobby = names[0] if len(names) == 1 else await self.push_screen_wait(
            Pick('WHICH LOBBY?', [(n, n) for n in names]))
        if not lobby:
            return
        rc, out = await self.tool_run('settings', lobby, '--json', timeout=60)
        try:
            cur = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            await self.push_screen_wait(Notice('SETTINGS', clean_block(out), warn=True))
            return
        show = lambda v: '' if v is None else str(v)
        fields = [('name', 'Name in the server list', show(cur.get('name'))),
                  ('max_players', 'Most players at once (1-127)', show(cur.get('max_players'))),
                  ('min_players', 'Players needed to start a game', show(cur.get('min_players'))),
                  ('map', 'Map it starts on', show(cur.get('map'))),
                  ('game', 'Game type it starts on', show(cur.get('game')))]
        fields += toggle_fields(cur) + vote_fields(cur)
        if cur.get('running') and not cur.get('live'):
            fields.append(('restart', 'Apply', [('Restart it now if nobody is playing', 'yes'),
                                               ('Save only: applies at the next restart', 'no')]))
        note = ('Map and game type must be names the server lists (F3 > CHANGE MAP shows them). Workshop maps: '
                'install the mod first (F12 > Install a Workshop mod).')
        if cur.get('live'):  # Reclaimer 0.9.18+: the server applies a saved change by itself, players stay on
            note += (' Saving applies it straight away: players stay on. A new name or starting map makes the '
                     'lobby restart by itself once nobody is playing.')
        note += toggle_note(cur) + vote_note(cur)
        got = await self.push_screen_wait(Form(f'SETTINGS · {lobby}', fields, verb='SAVE', note=note))
        if not got:
            return
        changes = [f'{k}={got[k]}' for k, *_ in fields if k not in ('restart', *TOGGLE_KEYS, *VOTE_KEYS)
                   and got.get(k, '') != show(cur.get(k)) and got.get(k, '') != '']
        changes += toggle_changes(cur, got) + vote_changes(cur, got)
        if not changes:
            self.notify('Nothing changed.', title=f'Settings · {lobby}', timeout=5)
            return
        warning = vote_warning(cur, got)
        if warning and not await self.push_screen_wait(Confirm("OLDER GAMES CAN'T VOTE ON THIS", warning,
                                                               verb='SAVE ANYWAY', danger=False)):
            self.notify('Nothing changed.', title=f'Settings · {lobby}', timeout=5)
            return
        flags = ['--restart'] if got.get('restart') == 'yes' else []
        rc, out = await self.tool_run('settings', lobby, *changes, *flags, '--json', timeout=POWER_TIMEOUT)
        try:
            r = json.loads(out.strip().splitlines()[-1])
            text, ok = clean(str(r.get('text', ''))), r.get('state') in ('saved', 'applied')
            if r.get('state') == 'refused':
                text = 'The server checked it and said no, so nothing changed: ' + text
        except (ValueError, IndexError):
            text, ok = clean_block(out), rc == 0
        if ok:
            self.notify(text, title=f'Settings · {lobby}: saved', timeout=12)
            self.action_refresh()
        else:
            await self.push_screen_wait(Notice(f'SETTINGS · {lobby}: NOT CHANGED', text, warn=True))

    async def playlist_answer(self, *args: str) -> tuple[bool, str]:
        """Run an `oni playlist` change; (it worked, the helper's sentence)."""
        rc, out = await self.tool_run('playlist', *args, '--json', timeout=POWER_TIMEOUT)
        r = add_answer(out)
        if r is None:
            return False, clean_block(out) or 'The oni helper did not answer.'
        return rc == 0 and r.get('state') in ('saved', 'applied', 'nothing'), clean(str(r.get('text', '')))

    async def lobby_playlist(self, lobby: str | None = None) -> None:
        """F12 > Playlist: one lobby's games, round and round until it's closed; every change goes through the helper
        (`oni playlist ... LOBBY`), which checks it, asks the server, backs up and saves, and the screen reopens on
        the new state with the helper's sentence on it."""
        from .lobby_playlist_ui import GameSettings, LobbyPlaylist, setting_note
        if lobby is None:
            names = await self.lobby_names()
            if not names:
                self.notify('Could not read your lobbies.', title='Playlist', severity='warning', timeout=8)
                return
            lobby = names[0] if len(names) == 1 else await self.push_screen_wait(
                Pick('PLAYLIST · WHICH LOBBY?', [(n, n) for n in names]))
            if not lobby:
                return
        cursor, message = 0, ''
        while True:
            rc, out = await self.tool_run('playlist', 'show', lobby, '--json', timeout=120)
            try:
                st = json.loads(out.strip().splitlines()[-1])
                if not isinstance(st, dict) or 'games' not in st:
                    raise ValueError(st)
            except (ValueError, IndexError):
                await self.push_screen_wait(Notice(f'PLAYLIST · {lobby}', clean_block(out) or
                                                   'The oni helper could not read this playlist.', warn=True))
                return
            if not st['games'] and st.get('why'):
                await self.push_screen_wait(Notice(f'PLAYLIST · {lobby}', clean(st['why'])))
                return
            got = await self.push_screen_wait(LobbyPlaylist(st, cursor, message))
            if not got:
                return
            what, i = got
            cursor, message = i, ''
            games = st['games']
            args = None
            if what in ('edit', 'all'):
                chosen = [games[i]] if what == 'edit' else [g for g in games if not g.get('coop')] or games
                title = (f"GAME {games[i]['n']} · {clean(games[i].get('map') or 'co-op')} / "
                         f"{clean(games[i].get('name') or games[i].get('game') or '')}") if what == 'edit' \
                    else f'ALL {len(games)} GAMES · {lobby}'
                res = await self.push_screen_wait(GameSettings(title, st['fields'], chosen, all_mode=what == 'all',
                                                               note=setting_note(st, chosen)))
                if not res:
                    continue
                pairs = [f'{k}={v}' for k, v in res['changes'].items()]
                args = ['set-all', lobby, *pairs] if res['all'] else ['set', lobby, str(games[i]['n']), *pairs]
            elif what == 'add':
                mp, md = await self.pick_map_and_mode(lobby)
                if not (mp and md):
                    continue
                at = min(i + 2, len(games) + 1)
                args, cursor = ['add', lobby, mp, md, '--at', str(at)], at - 1
            elif what == 'remove':
                g = games[i]
                if not await self.push_screen_wait(Confirm(
                        f"REMOVE GAME {g['n']}", f"{clean(g.get('map') or 'co-op')} / "
                        f"{clean(g.get('name') or g.get('game') or '')} leaves this lobby's playlist. UNDO brings it "
                        "back.", verb='REMOVE')):
                    continue
                args = ['remove', lobby, str(g['n'])]
            elif what in ('up', 'down'):
                to = i + (-1 if what == 'up' else 1)
                if not 0 <= to < len(games):
                    continue
                args, cursor = ['move', lobby, str(i + 1), str(to + 1)], to
            elif what == 'undo':
                if not await self.push_screen_wait(Confirm(
                        'UNDO', 'Put back what this change replaced:\n\n  '
                        + clean(str((st.get('undo') or {}).get('what', ''))), verb='UNDO', danger=False)):
                    continue
                args = ['undo', lobby]
            if not args:
                continue
            self.notify('Checking with the server and saving…', title=f'Playlist · {lobby}', timeout=4)
            ok, text = await self.playlist_answer(*args)
            if ok:
                message = text
            else:
                await self.push_screen_wait(Notice(f'PLAYLIST · {lobby}: NOT CHANGED', text, warn=True))

    async def bot_answer(self, *args: str, timeout: float = 300) -> tuple[bool, str]:
        """Run an `oni bot` change; (it worked, the helper's sentence)."""
        rc, out = await self.tool_run('bot', *args, '--json', timeout=timeout)
        r = add_answer(out)
        if r is None:
            return False, clean_block(out) or 'The oni helper did not answer.'
        ok = rc == 0 and r.get('state') in ('added', 'applied', 'saved', 'nothing', 'playing', 'stopped', 'removed',
                                             'off', 'on')
        return ok, clean(str(r.get('text', '')))

    async def pick_bot_music(self, songs: list, title: str) -> list | None:
        """The music, then whether it loops: the helper's --music arguments, or None."""
        from .bots_ui import HOW_TO_ADD_MUSIC, RIGHTS, music_args, music_choices
        if not any(not s.get('why') for s in songs):
            await self.push_screen_wait(Notice(title, 'There is no song in the Music folder the bot can play yet.\n\n'
                                               + HOW_TO_ADD_MUSIC + '\n\n' + RIGHTS, warn=True))
            return None
        while True:
            choice = await self.push_screen_wait(Pick(f'{title} · WHAT DOES IT PLAY?', music_choices(songs)))
            if not choice:
                return None
            if not choice.startswith('bad:'):
                break
            self.notify('That song can\'t be played; pick another one.', severity='warning', timeout=6)
        one = choice.startswith('song:')
        loop = await self.push_screen_wait(Pick(f'{title} · WHEN IT ENDS', [
            ('Play it again from the start (loop)' if one else 'Start the folder again (loop)', 'loop'),
            ('Stop after it' if one else 'Stop after the last song', 'once')]))
        if not loop:
            return None
        return music_args(choice, loop == 'loop')

    async def song_requests(self, dj: dict) -> tuple[str | None, str]:
        """F12 > Bots > SONG REQUESTS: on for every lobby that can have it, or off everywhere, after one question.
        (the helper's sentence, '') or (None, why not)."""
        from .bots_ui import REQUESTS_WHAT, RIGHTS
        if dj.get('on'):
            on = [clean(r['lobby']) for r in dj.get('lobbies') or [] if r.get('on')]
            if not await self.push_screen_wait(Confirm(
                    'TURN OFF SONG REQUESTS', f"The DJ leaves {', '.join(on)} and !dj stops working there. The lobby's "
                    "settings go back to how they were.", verb='TURN OFF')):
                return None, ''
            args = ['off']
        else:
            can = [r for r in dj.get('lobbies') or [] if r.get('can')]
            if not can:
                why = next((clean(str(r.get('why') or '')) for r in dj.get('lobbies') or [] if r.get('why')), '')
                return None, why or 'There is no lobby to turn it on for yet.'
            names = ', '.join(clean(r['lobby']) for r in can)
            if not await self.push_screen_wait(Confirm(
                    'TURN ON SONG REQUESTS', f"{REQUESTS_WHAT}\n\nLobbies: {names}. Players stay on.\n\n{RIGHTS}",
                    verb='TURN ON', danger=False)):
                return None, ''
            args = ['on', *[r['lobby'] for r in can]]
        return await self.dj_run(*args)

    async def song_kicks(self, dj: dict) -> tuple[str | None, str]:
        """F12 > Bots > AUTO-KICK: may the DJ kick players by itself over song votes? Off unless the host says so."""
        what = clean(str(dj.get('kicks_what') or ''))
        if dj.get('kicks'):
            ask = Confirm('TURN OFF AUTO-KICK', what + '\n\nOff: nobody is kicked over songs. The music keeps playing.',
                          verb='TURN OFF', danger=False)
        else:
            ask = Confirm('TURN ON AUTO-KICK', what + '\n\nA kicked player has to wait before rejoining, as after any '
                          'kick on your server.', verb='TURN ON')
        if not await self.push_screen_wait(ask):
            return None, ''
        return await self.dj_run('kicks', 'off' if dj.get('kicks') else 'on')

    async def dj_run(self, *args: str) -> tuple[str | None, str]:
        """One `oni dj ...`: (its sentence, '') or (None, why not)."""
        self.notify('Working on it…', title='Song requests', timeout=6)
        rc, out = await self.tool_run('dj', *args, '--json', timeout=300)
        r = None
        for ln in reversed(out.strip().splitlines()):
            try:
                r = json.loads(ln)
                break
            except ValueError:
                continue
        if not isinstance(r, dict):
            return None, clean_block(out) or 'The oni helper did not answer.'
        text = clean(str(r.get('text', '')))
        text = text[:1].upper() + text[1:]
        return (text, '') if rc == 0 else (None, text)

    async def read_song_requests(self) -> dict | None:
        """`oni dj status --json`, or None on a server whose helper doesn't have it."""
        rc, out = await self.tool_run('dj', 'status', '--json', timeout=60)
        if rc == 2:
            return None
        for ln in reversed(out.strip().splitlines()):
            try:
                x = json.loads(ln)
            except ValueError:
                continue
            if rc == 0 and isinstance(x, dict) and isinstance(x.get('lobbies'), list) and 'how' in x:
                return x
        return {'error': clean_block(out)[:160] or 'the oni helper did not answer'}

    async def lobby_bots(self) -> None:
        """F12 > Bots: every bot with its state; round and round until it's closed. Every change is the helper's
        (`oni bot add|play|stop|next|music|off|on|remove LOBBY NAME --json`); the screen reopens with its sentence."""
        from .bots_ui import RIGHTS, BotsScreen
        cursor, message = 0, ''
        while True:
            rc, out = await self.tool_run('bot', 'list', '--json', timeout=120)
            st = None
            for ln in reversed(out.strip().splitlines()):  # its last JSON line: a stray line after it is skipped
                try:
                    x = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(x, dict) and 'bots' in x:
                    st = x
                    break
            if st is None:
                await self.push_screen_wait(Notice('BOTS', clean_block(out) or 'The oni helper could not list the bots.',
                                                   warn=True))
                return
            dj = await self.read_song_requests()
            screen = BotsScreen(st, cursor, message, dj)
            got = await self.push_screen_wait(screen)
            if not got:
                return
            what, b = got
            cursor, message = screen.cursor, ''
            args = None
            if what in ('requests', 'autokick'):
                done, why = await (self.song_kicks if what == 'autokick' else self.song_requests)(dj or {})
                message = done or ''
                if why:
                    await self.push_screen_wait(Notice('SONG REQUESTS: NOT DONE', why, warn=True))
                continue
            if what == 'add':
                if dj and not dj.get('error') and not dj.get('on'):
                    who = await self.push_screen_wait(Pick('WHO PICKS THE MUSIC?', [
                        (Text.assemble(('Your players do: song requests', WHITE), ('   they type !dj and a song name or '
                                                                                'YouTube link', DIM)), 'players'),
                        (Text.assemble(('You do: your own .wav songs', WHITE), ('   from the Music folder', DIM)), 'host')]))
                    if who != 'host':
                        if who == 'players':
                            done, why = await self.song_requests(dj)
                            message = done or ''
                            if why:
                                await self.push_screen_wait(Notice('SONG REQUESTS: NOT DONE', why, warn=True))
                        continue
                lobs = st.get('lobbies') or []
                if not lobs:
                    await self.push_screen_wait(Notice('ADD DJ BOT', 'Could not read your lobbies.', warn=True))
                    continue
                opts = [(Text.assemble((clean(l['lobby']), WHITE), (f"  {clean(l.get('name') or '')}", DIM),
                                       ('' if l.get('can_add') else f"   {clean(l.get('why') or '')}", AMBER)),
                         l['lobby']) for l in lobs]
                lobby = lobs[0]['lobby'] if len(lobs) == 1 else await self.push_screen_wait(
                    Pick('ADD DJ BOT · WHICH LOBBY?', opts))
                if not lobby:
                    continue
                row = next((l for l in lobs if l['lobby'] == lobby), {})
                if not row.get('can_add', True):
                    await self.push_screen_wait(Notice(f'ADD DJ BOT · {lobby}', clean(row.get('why') or ''), warn=True))
                    continue
                f = await self.push_screen_wait(Form(f'ADD DJ BOT · {lobby}', [('name', 'The bot\'s name', 'DJ')],
                                                     verb='NEXT', required=('name',),
                                                     note='Players see this name in chat and in voice, marked [BOT]. '
                                                          'Up to 15 letters or numbers; spaces, _ and - too.'))
                if not f:
                    continue
                music = await self.pick_bot_music(st.get('songs') or [], f'ADD DJ BOT · {lobby}')
                if not music:
                    continue
                if not await self.push_screen_wait(Confirm(
                        f"ADD DJ BOT · {lobby}", f"{clean(f['name'])} joins {lobby} and starts playing.\n\n{RIGHTS}",
                        verb='ADD', danger=False)):
                    continue
                args = ['add', lobby, f['name'], *music]
            elif what == 'music':
                music = await self.pick_bot_music(st.get('songs') or [], f"MUSIC · {clean(b['name'])}")
                if not music:
                    continue
                args = ['music', b['lobby'], b['name'], *music]
            elif what == 'remove':
                if not await self.push_screen_wait(Confirm(
                        f"REMOVE {clean(b['name'])}", f"{clean(b['name'])} leaves {clean(b['lobby'])} and is removed. "
                        "When it's the lobby's last bot, the lobby's settings go back to how they were before it.",
                        verb='REMOVE')):
                    continue
                args = ['remove', b['lobby'], b['name']]
            elif what == 'power':
                args = ['on' if not b.get('enabled', True) else 'off', b['lobby'], b['name']]
            elif what in ('play', 'stop', 'next'):
                args = [what, b['lobby'], b['name']]
            if not args:
                continue
            self.notify('Working on it…' if args[0] != 'add' else 'Adding the bot: this takes up to half a minute…',
                        title='Bots', timeout=6)
            ok, text = await self.bot_answer(*args)
            if ok:
                message = text
            else:
                await self.push_screen_wait(Notice('BOTS: NOT DONE', text, warn=True))

    async def pick_map_and_mode(self, lobby: str) -> tuple[str | None, str | None]:
        """A map, then a game type, from the lobby's own lists (the map browser, which finds by any part of a name)
        when it's running; else typed, and the server checks the names when it starts."""
        st = next((s for s in self.stations if lobby in (getattr(s.server, 'name', None), s.label)), None)
        if st is not None and st.online and st.data.get('maps', {}).get('entries') \
                and st.data.get('modes', {}).get('entries'):
            mp = await self.browse(st, 'maps', f'ADD A GAME · {lobby} · MAP')
            md = mp and await self.browse(st, 'modes', f'ADD A GAME · {mp} · GAME TYPE')
            return mp, md
        f = await self.push_screen_wait(Form(
            'ADD A GAME', [('map', 'Map (as the server names it)', ''), ('game', 'Game type', '')], verb='ADD',
            required=('map', 'game'), note=f"{lobby} isn't running, so its maps can't be listed: type the names. "
                                           "The server checks them when it starts."))
        return (f['map'], f['game']) if f else (None, None)

    async def workshop_install(self) -> None:
        got = await self.push_screen_wait(Form('INSTALL A WORKSHOP MOD', [
            ('link', 'Steam Workshop link (or the item number)', '')], verb='INSTALL', required=('link',),
            note='Halo 3 mods from Halo: The Master Chief Collection\'s Steam Workshop. It downloads with YOUR Steam '
                 'account (it must own MCC): if this server is signed out of Steam, the next screen asks you to sign '
                 'in. Steam asks for the password itself; oni never sees it.'))
        if not got:
            return
        tool = self.playlist_tool()
        try:
            with self.suspend():  # back to the plain terminal: Steam's own password / Steam Guard prompts need it
                print('\n=== oni: installing a Workshop mod ===\n', flush=True)
                subprocess.run([tool, 'workshop', 'add', got['link']])
                try:
                    input('\nPress Enter to go back to oni... ')
                except EOFError:
                    pass
        except Exception:  # no real terminal (tests, some web consoles): run it here, sign-in not possible
            rc, out = await self.tool_run('workshop', 'add', got['link'], timeout=3600)
            await self.push_screen_wait(Notice('WORKSHOP', clean_block(out), warn=rc != 0))
        self.action_refresh()

    @on(Button.Pressed, '#jobs-btn')
    def _jobs_button(self, e: Button.Pressed) -> None:
        e.stop()
        self.action_jobs()

    @on(Button.Pressed, '#updates-btn')
    def _updates_button(self, e: Button.Pressed) -> None:
        e.stop()
        self.action_updates()

    @work(exclusive=True, group='dialog')
    async def action_jobs(self) -> None:
        from .automation_ui import automation_dialog
        await automation_dialog(self, await self.lobby_names())

    async def lobby_names(self) -> list:
        rc, out = await self.power_run('status', '--json')
        try:
            return [l['service'] for l in json.loads(out)] if rc == 0 else []
        except (ValueError, KeyError):
            return []

    @work(exclusive=True, group='dialog')
    async def action_give_role(self) -> None:
        """e on F1: give the selected player ADMIN, VIP or MOD."""
        from .automation_ui import add_role
        from .rules import RuleStore
        p = self.cur_player()
        pid = str((p or {}).get('player_id') or (p or {}).get('id') or '')
        if not p or len(pid) != 64:
            self.notify('Choose a player on F1 first (their ID must be known).', title='Roles', timeout=6)
            return
        try:
            await add_role(self, RuleStore(), await self.lobby_names(), (pid, clean(str(p.get('name') or ''))))
        except (OSError, ValueError) as exc:
            self.notify(clean(str(exc)), title='Roles', severity='error', timeout=10)

    @work(exclusive=True, group='dialog')
    async def action_updates(self) -> None:
        from .jobs_ui import updates_dialog
        await updates_dialog(self)

    @on(Button.Pressed, '#power-btn')
    def _power_button(self, e: Button.Pressed) -> None:
        e.stop()
        self.action_power()

    def playlist_tool(self) -> str:
        return os.environ.get('ONI_POWER_HELPER') or os.environ.get('IBIGS_ONI_POWER', '')  # the oni wrapper: `oni playlist ...` as well as start/stop

    async def power_run(self, *args):
        if not self.playlist_tool():
            return 127, 'Start/stop needs the IBIGS oni command: leave and type  oni servers'
        return await self.tool_run(*args, timeout=POWER_TIMEOUT)

    async def remove_or_restore(self, action, chosen, lobs, removed) -> None:
        """REMOVE one lobby (stopped, out of the list, kept 7 days) or RESTORE one removed before."""
        if action == 'restore':
            if not removed:
                return
            pick = await self.push_screen_wait(Pick('RESTORE WHICH LOBBY?', [
                (f"{clean(str(g['lobby']))}  {clean(str(g.get('name', '')))}  ({g.get('days_left', '?')} day(s) left)",
                 g['folder']) for g in removed]))
            if not pick:
                return
            rc, out = await self.power_run('restore', pick, '--json')
        else:
            if len(chosen) != 1:
                self.notify('Pick ONE lobby to remove (not ALL SERVERS).', title='Remove', severity='warning')
                return
            lob = chosen[0]
            if len(lobs) <= 1:
                self.notify("That's your only lobby, so it stays. Use STOP instead.", title='Remove',
                            severity='warning', timeout=8)
                return
            hot = busy(lob)
            body = (f"{lob['service']}  {clean(str(lob.get('name', '')))}\n\nIt stops and disappears from your list. "
                    "Its settings, stats and bans are kept for 7 days: F7 → RESTORE brings it back as it was. "
                    "Your game files, maps and other lobbies are not touched.")
            if hot:
                who = ', '.join(clean(p) for p in (lob.get('players') or [])) or 'people MAY be playing'
                body += f"\n\n!! Players on it: {who}. They will be DISCONNECTED."
            if not await self.push_screen_wait(Confirm(f"REMOVE {lob['service'].upper()}", body,
                                                       verb='DISCONNECT + REMOVE' if hot else 'REMOVE')):
                return
            rc, out = await self.power_run('remove', lob['service'], '--yes', *(['--force'] if hot else []), '--json')
        try:
            r = json.loads(out.strip().splitlines()[-1])
            text, ok = clean(str(r.get('text', ''))), r.get('state') in ('removed', 'restored')
        except (ValueError, IndexError):
            text, ok = clean_block(out), rc == 0
        if ok:
            self.notify(text, title=action.capitalize(), timeout=15)
        else:
            await self.push_screen_wait(Notice(f'{action.upper()}: NOT DONE', text, warn=True))
        self.action_refresh()

    async def add_lobby(self) -> tuple[str, str] | None:
        """ADD LOBBY: what will happen (or why it can't), an optional name, a confirmation, then `oni add`. Returns
        (the new lobby, the address players join it at) once it is added, else None."""
        rc, out = await self.power_run('add', '--check', '--json')
        plan = add_answer(out)
        if plan is None:
            await self.push_screen_wait(Notice('ADD LOBBY', 'Adding a lobby needs a newer version of this console. '
                                               'Update it with F9, then open F7 again.', warn=True))
            return None
        if plan['state'] != 'ready':
            await self.push_screen_wait(Notice('ADD LOBBY: NOT POSSIBLE RIGHT NOW', clean(str(plan.get('text', ''))),
                                               warn=True))
            return None
        lobby, address = clean(str(plan.get('lobby', ''))), clean(str(plan.get('address', '')))
        name = clean(str(plan.get('name', '')))
        while True:
            got = await self.push_screen_wait(Form('ADD LOBBY', [('name', 'Name in the server list (change it if '
                                                                          'you like, up to 48 characters)', name)],
                                                   verb='NEXT', note=clean(str(plan.get('text', '')))))
            if not got:
                return None
            name = ' '.join(str(got.get('name', '')).split()) or clean(str(plan.get('name', '')))
            if len(name) <= 48:
                break
            self.notify(f'That name is {len(name)} characters; the server list shows up to 48.', title='Add lobby',
                        severity='warning', timeout=8)
        left = plan.get('left_after')
        body = (f"{lobby}  {name}\n\nA new lobby for up to {plan.get('players', 16)} players, with its own settings: "
                "nothing is copied from your other lobbies (no bans, stats or admins). It starts as soon as it is "
                f"added (usually 1-3 minutes) if Halo 3 is installed on the server.\n\nPlayers join it at: {address}")
        if isinstance(left, int):
            body += f"\nYour plan then has room for {left} more lobb{'y' if left == 1 else 'ies'}."
        if not await self.push_screen_wait(Confirm('ADD LOBBY', body, verb='ADD LOBBY', danger=False)):
            return None
        self.notify(f'Adding {lobby}…', title='Add lobby', timeout=8)
        # --expect: the lobby and port shown above, or nothing (the helper's own start is bounded at 10 minutes)
        rc, out = await self.tool_run('add', '--yes', '--no-wait', '--json',
                                      f"--expect={plan.get('lobby')}:{plan.get('port')}", '--', name,
                                      timeout=POWER_TIMEOUT + 300)
        r = add_answer(out)
        if not r or r.get('state') != 'added':
            await self.push_screen_wait(Notice('ADD LOBBY: NOT DONE', clean(str((r or {}).get('text', ''))) or
                                               'The lobby could not be added this time. Open F7 to see your lobbies, '
                                               'then try again; if it keeps happening, ask IBIGS support.', warn=True))
            return None
        lobby, address = clean(str(r.get('lobby', lobby))), clean(str(r.get('address', address)))
        if r.get('started') and self.playlist_tool():
            from .jobs_ui import UpdateProgress
            await self.push_screen_wait(UpdateProgress(f'ADD LOBBY: {lobby}', self.playlist_tool(), None,
                                                       wait_minutes=20))
        elif not r.get('started'):
            await self.push_screen_wait(Notice('ADD LOBBY', clean(str(r.get('text', '')))))
        self.action_refresh()
        return lobby, address

    @work(exclusive=True, group='dialog')
    async def action_power(self) -> None:
        await self.power_flow()

    async def power_flow(self) -> None:
        """F7: the START / STOP window and whatever is chosen in it."""
        select, note = None, ''
        while True:
            rc, out = await self.power_run('status', '--json')
            try:
                lobs = json.loads(out.strip().splitlines()[0]) if rc == 0 else None
            except (ValueError, IndexError):
                lobs = None
            if not lobs:
                self.notify(out.strip() or 'Could not read the server list.', title='Start/Stop', severity='warning',
                            timeout=10)
                return
            rc2, out2 = await self.power_run('restore', '--json')
            try:
                removed = json.loads(out2.strip().splitlines()[-1]) if rc2 == 0 else []
            except (ValueError, IndexError):
                removed = []
            choice = await self.push_screen_wait(PowerPanel(lobs, removed if isinstance(removed, list) else [],
                                                            select=select, note=note))
            if not choice:
                return
            action, services = choice
            if action != 'add':
                break
            added = await self.add_lobby()
            if not added:  # cancelled, or not possible: back to F7 as it was
                select, note = None, ''
                continue
            # back to F7 with the new lobby picked and its address: the list shows it straight away; the other
            # screens (players, chat, maps) list the servers this console opened with, so it joins them next time
            select = added[0]
            note = (f'NEW: {added[0]} · players join it at {added[1]}. To see it on the other screens too, leave '
                    'the console (Ctrl+Q) and open it again.')
        chosen = [l for l in lobs if l['service'] in services]
        if action in ('remove', 'restore'):
            await self.remove_or_restore(action, chosen, lobs, removed)
            return
        if action == 'start':
            todo = [l for l in chosen if not l.get('running')]
        elif action == 'stop':
            todo = [l for l in chosen if l.get('running')]
        else:
            todo = chosen
        if not todo:
            self.notify(f"Nothing to {action}: already {'running' if action == 'start' else 'stopped'}.",
                        title='Start/Stop', timeout=6)
            return
        hot = [l for l in todo if busy(l)] if action != 'start' else []
        lines = [f"{action.upper()} {len(todo)} server(s):", '']
        lines += [f"  {l['service']}  {clean(str(l.get('name', '')))}  players {players_of(l)}" for l in todo]
        if hot:
            lines += ['']
            for l in hot:
                who = ', '.join(clean(p) for p in (l.get('players') or []))
                lines.append(f"  !! {l['service']}: " + (f"{len(l['players'])} online: {who}" if l.get('players')
                                                          else "player list unreadable: people MAY be playing"))
            lines.append(f"  They will be DISCONNECTED{' for about a minute' if action == 'restart' else ''}.")
        if action == 'stop':
            lines += ['', 'Stopped servers stay stopped (also after a reboot) until you start them again.']
        verb = (f'DISCONNECT PLAYERS + {action.upper()}' if hot else action.upper())
        if not await self.push_screen_wait(Confirm(f'CONFIRM {action.upper()}', '\n'.join(lines), verb=verb,
                                                   danger=bool(hot) or action != 'start')):
            return
        if hot and not await self.push_screen_wait(Confirm('PLAYERS ARE ONLINE',
                f'Last check: {len(hot)} server(s) may have players. Really {action}?', verb=verb)):
            return
        self.notify(f"{action.capitalize()}ing {', '.join(l['service'] for l in todo)}... (a clean stop can take up "
                    "to 45 s per server)", title='Start/Stop', timeout=8)
        # The helper re-reads occupancy immediately before acting. An earlier empty snapshot
        # is not permission to disconnect somebody who joined while the dialog was open.
        flags = ['--yes', '--force'] if hot else ['--yes']
        rc, out = await self.power_run(action, *[l['service'] for l in todo], *flags)
        if rc == 4:
            self.notify('Player occupancy changed or is uncertain. Nothing was stopped. Open F7 again to review '
                        'the current players before retrying.', title='Start/Stop: review players',
                        severity='warning', timeout=15)
            self.action_refresh()
            return
        if rc != 0 or 'NOT ' in out or 'did not stay up' in out:
            # the helper says exactly what's wrong (a typo with its line, a missing mod, the lobby's last log lines)
            await self.push_screen_wait(Notice(f"{action.upper()}: PROBLEM", clean_block(out), warn=True))
        elif action in ('start', 'restart') and self.playlist_tool():
            # 2026-10-15: follow the lobbies until they're online (or say what they wait on), instead of leaving
            # "RUNNING ?" for the customer to puzzle over
            from .jobs_ui import UpdateProgress
            await self.push_screen_wait(UpdateProgress(f"{action.upper()}: {', '.join(l['service'] for l in todo)}",
                                                       self.playlist_tool(), None, wait_minutes=20))
        else:
            done = [ln.strip() for ln in out.splitlines() if 'done.' in ln or 'already' in ln or 'left stopped' in ln]
            self.notify('\n'.join(done) or out.strip()[-400:], title=f"{action.capitalize()}: done", timeout=15)
        self.action_refresh()
