# IBIGS Reclaimer terminal

## The end-of-game vote's size (next release)

**F12 → Lobby settings.** A hosting customer asked for more games on the end-of-game vote. Project Reclaimer 0.10.13
lets a server choose how many games each vote offers (`vote_choices`: 0 for no vote, or 2 to 7; 3 by default) and
whether it offers None of the above (`vote_veto`, on by default), live from the next vote. Customers now choose both
per lobby, from the console or the `oni` command line.

- **The screen.** The lobby's SETTINGS screen has two more rows: **Games on the end-of-game vote** (*3 games (the
  default)*, 2, 4, 5, 6, *7 games (the most)*, or *No vote: the next game is picked at random, by weight*) and **None
  of the above on the vote** (*On: players can turn down all the games (the default)* / *Off: the vote always picks
  one of its games*). Only a row whose choice changed is sent. The note says the rows apply from the next vote, that
  players whose game is 0.10.12 or older can vote only on 3 games with None of the above (on any other vote they see
  no vote and read the games in the chat), and names a playlist that sets its own vote, whose own counts over the
  rows. Saving any vote other than 3 games with None of the above asks first: *OLDER GAMES CAN'T VOTE ON THIS* (SAVE
  ANYWAY / ABORT, ABORT focused); no vote at all asks nothing. The F12 getting-started checklist and the F1 help (F12
  › PLAYLIST › The vote) point to it.
- **The helper** (`oni settings LOBBY vote_choices=N vote_veto=on|off`, `default` for either) works like the server
  list and Stats & EXP rows: the keys go into the lobby's own `[[server]]` block (which wins over `[defaults]` and the
  environment) and come out again at the game's default (3 games, None of the above on) unless `[defaults]` names
  them; a backup in `.oni-backup`, the file re-read and compared, the server's own reload answer read, and the file put
  back on a refusal. Short form: `oni vote [LOBBY|all] [GAMES] [veto=on|off]` (`oni vote h3-01 5`, `oni vote all 4
  veto=off`, `oni vote h3-01 default`); with no value it shows each lobby's vote. More than 7 games and 1 game are
  refused in plain words (7 is the game's most on 0.10.13). `oni settings LOBBY --json` adds `vote_choices`,
  `vote_veto`, `can_vote` and `playlist_vote` (each of the lobby's playlist files that sets its own: `file`, `name` and
  the key or keys it names; read only); a change's answer adds `older_games_cant_vote`, and its sentence says who
  can't vote. `oni doctor` names a lobby whose vote older games can't use, with the command that undoes it.
- **Game versions.** Both keys exist from Project Reclaimer **0.10.13** (its release notes and docs/servers.md, "The
  ballot's size"; 0.10.12's have neither). A 0.10.12 or older server refuses a settings file or playlist that names
  either, so the helper reads the lobby's container version first and refuses politely on an older one (or when it
  can't tell). The console shows the rows only when the helper says the server can take them, and says why otherwise
  (update the game with F9, or start the lobby once). The playlist editor's checks read a playlist's own
  `vote_choices` / `vote_veto` from 0.10.13 (0 or 2-7; true or false) and name them as unknown to an older server.

## Bots: a DJ for a lobby's voice chat (0.9.0+ibigs.38)

**F12 → Bots.** A paying host asked how to "connect a DJ bot". Project Reclaimer 0.10 ships `reclaimer-bot`, which
joins a dedicated server's chat and voice (players see it marked `[BOT]`; it takes no player slot) when the server has
`allow_bots = true` and the bot's player ID holds a role with `bots.run`. By hand that was a download, a key, two
settings edits and a command line. Now it's one screen, and the `oni` helper does the rest.

- **The screen.** Every bot with its lobby, its state (*playing <song> (N players on)*, *stopped*, *joining*, *can't
  reach the lobby: why*, *switched off*) and its music; a fuzzy find box; ADD DJ BOT (a), PLAY (p), STOP (s), NEXT SONG
  (n, for a bot that plays the whole folder), CHANGE MUSIC (m), TURN OFF / TURN ON (o), REMOVE (Del, asks first). The
  getting-started checklist, the F1 help (an F12 › BOTS page) and the welcome note point to it.
- **Add.** Which lobby (a lobby whose game is too old says so plainly), a name (1-15 letters, numbers, spaces, `_` or
  `-`: the game's nickname rules), the music (the whole Music folder shuffled or in order, or one song; a song the bot
  can't play is listed with why), and loop or once. Then it joins and plays. The screens say *Use music you have the
  right to play*; nothing else is said about music rights.
- **Music.** `.wav` files (PCM or float, any rate) in the content folder's `Music` folder: the Upload folder moves a
  `.wav` there by itself (checked to be a WAV file, up to 100 MB; the same name again replaces it), or SFTP. A song can
  be up to 10 minutes and 100 MB: the bot holds a song in memory about six times over while it plays it.

### What the helper does (`oni bot`)

```
oni bot list [--json]                      every bot: lobby, music, state (and with --json each lobby's can_add/why)
oni bot songs [--json]                     the Music folder's songs, with their length or why they can't be played
oni bot add LOBBY NAME [--music all|SONG] [--shuffle] [--loop] [--check]
oni bot play|stop|next LOBBY NAME
oni bot music LOBBY NAME --music all|SONG [--shuffle] [--loop]
oni bot off|on LOBBY NAME                  off: it leaves and stays off, also after a reboot, until on
oni bot remove LOBBY NAME
```

Every command takes `--json` (`{"lobby", "name", "state", "text"}`; state `added`, `playing`, `stopped`, `removed`,
`off`, `on`, `saved`, `refused` or `failed`) and holds the same lock as add / remove / restore of lobbies.

- **The program, pre-packaged.** Every oni release carries the Linux x86_64 `reclaimer-bot` builds of the game
  versions it knows (`bots/` in the bundle: 0.10.11 and 0.10.12 in ibigs.38), each pinned in the kit's `bots.lock`
  (the game release's tarball sha256, which its SHA256SUMS.txt, the GitHub asset digest and our download all agreed
  on, and the program's own sha256) and checked again by the bundle's SHA256SUMS. The bot that matches the lobby's game
  version (its image label, as the hide / Stats toggles read it) is checked against its sha256 and copied to
  `/var/lib/ibigs/bots/bin/` (so an update that prunes an older release never pulls a running bot's program away). A
  game newer than every carried bot gets the newest one (a bot presents the release the server advertises). Bots need
  game **0.10.11** or newer (the first bot that rejoins by itself and says every error in words); `allow_bots` itself
  exists since 0.10.0. Customers download nothing; there is no mirror path for bots: they come with the signed release.
- **The sandbox.** One container per bot, of the lobby's own image (already on the server; only its glibc is used),
  running only the bot program: `--read-only`, `--cap-drop ALL`, `no-new-privileges`, user `61000:61000` (owns nothing
  on the host but its key file), `--memory 768m` (no swap), `--cpus 0.25`, `--pids-limit 32`, `nofile 256`, no core
  dumps, no health check, logs 2 x 1 MB. Network: the internal Docker network `ibigs-bots` (no route out, no DNS, bots
  can't reach each other); the host is its gateway, and the lobby is reached on its game port there (lobbies run on
  the host network). A firewall chain `IBIGS-BOTS` (INPUT from that bridge; made again by the driver after a reboot,
  taken out with the last bot) lets the bots reach only the lobbies' UDP game ports: not SSH or anything else that
  listens on all addresses. Nothing listens in the box; RCON (127.0.0.1) and the web console are out of reach. Mounts, all read-only: the program, its key file
  (its identity) and the `Music` folder. It never sees the stack, the lobby's settings, the RCON password or the host.
- **The settings.** The lobby's own `[[server]]` block gets `allow_bots = true` and a `[server.roles.ibigs-bots]`
  table (title DJ, rank 11: mods can still mute or kick it; `can = ["bots.run"]`, `players` = the bots' IDs), written
  like the hide / Stats toggles: a backup in `.oni-backup`, the file re-read and compared (a layout it can't edit
  safely is refused), the server's own reload answer read, and the file put back on a refusal (and then nothing is
  added). Removing the lobby's last bot takes the role out and puts `allow_bots` back as it was before the first bot
  (absent, true or false): the same settings as before (an `allow_bots` line that was there may move to the end of
  its block).
- **The key.** Made by the bot's own `id` in the same sandbox with no network at all, then kept as
  `/var/lib/ibigs/bots/keys/<bot>.key` (owner 61000, 0400, in a root-only folder). Never printed. Removed with the bot.
- **The driver.** `ibigs-bot@<bot>.service` (enabled: back after a reboot; `off` disables it) runs `oni bot-run <bot>`
  as root under `ProtectSystem=strict`. It starts the container (`join GATEWAY:PORT --name NAME --key /bot/key
  --reconnect`, and the lobby's join password if it has one), sends `{"play": "wav:/music/<song>", "loop": ...}`,
  `{"stop": true}` and `{"quit": true}` on its stdin, follows `joined`, `members`, `played` (the next song), `error` (a
  song it can't play is skipped; three in a row stop it with why), `left` and `reconnecting`, and writes
  `/run/ibigs-bots/<bot>.json` for the screen. Play / stop / next / music are a numbered command in
  `/var/lib/ibigs/bots/bots.json` plus a reload (SIGHUP). A lobby that is stopped, changed (a game update, a new port
  or password) or gone is waited for and rejoined with the matching program; a song that ends the bot for memory is
  skipped from then on.
- **Room.** A lobby takes 8 bots (the game's limit). A bot needs about 1 GB of free memory to start and a quarter of a
  core within the plan's processor budget next to the running lobbies; otherwise it says so plainly.
- **Measured on a test server (3 Dec 2026, 0.10.12).** Steady: about 1 % of a core and 17-170 MiB while playing; loading a
  7-minute 48 kHz stereo WAV peaked at 480 MiB, a 100 MB one at 593 MiB (which is why the limit is 768 MiB). From
  inside the box: `/srv/ibigs` doesn't exist, `/` is read-only, no capabilities, no route to 1.1.1.1, GitHub, RCON,
  the web console or the host's loopback.

## A lobby's playlist, game by game (0.9.0+ibigs.37)

**F12 → Playlist.** A paying host couldn't turn sprint on. In Project Reclaimer 0.10.12 sprint in a playlist is each
game's own setting (`"world": {"sprint": "unlimited"}` on every entry); a saved map's own sprint is deliberately left
out in a playlist; an entry's `world` replaces the saved map's whole world block; and one wrong key, type or value
makes the server refuse the WHOLE playlist when it starts. Customers now change their games from the console, and
nothing that the server would refuse is ever written.

- **The screen.** F12 → Playlist → the lobby: every game it plays (map, game type, and badges such as *Sprint 160%*,
  *Weight 2*, *Teams*, *Free for all*, *Anti-cheat off*), a fuzzy find box, and EDIT (Enter), ALL GAMES… (g), ADD (a),
  REMOVE (Del), UP / DOWN ([ ]), UNDO (u). The note under the list says when changes take effect, names the other
  lobbies that play the same file, and shows anything the server would refuse in the file as it is now. The F12
  getting-started checklist and the F1 help (an F12 › PLAYLIST page) point to it.
- **One game.** Sprint (Off / Unlimited / Stamina; Unlimited shows the speed slider, Stamina also how long it lasts;
  Off hides both), how often it comes up (weight), the lobby sizes it's offered at and offered more often at, teams
  (the game type's own / Teams / Free for all), its name on the vote, player size, movement (each map's own game,
  Halo 3, Halo: Reach), Forge shortcuts, anti-cheat, team-only voice and shuffling teams before it. Only what that game
  can take on that server is shown; the note says what isn't and why. SAVE, or SAVE FOR ALL GAMES (what was changed on
  the screen, for every game; a changed sprint speed brings the sprint choice with it).
- **All games.** ALL GAMES… starts every row at *Leave each game as it is*; what is set is written to every game that
  can take it, and the answer says which were skipped and why. The sprint case is one choice and one click.
- **Add.** The map browser, then the game type browser, of that lobby (both find by any part of a name, ReclaimerForge
  installs included) while it runs. A stopped lobby can't check names, so typed names are taken only when they can be
  told without it (Halo 3's own maps and game types, Workshop base maps, saved files in the content folder); otherwise
  it says to start the lobby first. The game goes in after the selected one.
- **The world block.** Writing a world setting on an entry that names a saved map or game type and has no world yet
  copies that saved file's own world settings (the game type's win, as the game reads them; found in the content
  folder's Maps and Game Modes by file name or saved name) into it first, sprint excepted, so player size,
  movement and the rest aren't lost; the answer names what was kept. An entry's existing world keeps every other
  setting. Sprint Off takes sprint and its speed and duration out; a world left empty is taken out, so the saved map's
  own world settings apply again.

**Commands** (the console runs these; every answer has `--json`):

| command | what it does |
|---|---|
| `oni playlist show LOBBY [--json]` | the games, their badges and settings; with `--json` also every setting's range, which games can't take which setting and why, and the last change UNDO would put back |
| `oni playlist set LOBBY GAME setting=value ...` | one game (its number in `show`) |
| `oni playlist set-all LOBBY setting=value ...` | every game that can take it; the rest are named as skipped |
| `oni playlist add LOBBY MAP GAME_TYPE [--at N] [setting=value ...]` | a new game (at the end, or at place N) |
| `oni playlist remove LOBBY GAME` / `move LOBBY GAME TO` | take a game out (a playlist keeps at least one) / move it |
| `oni playlist undo LOBBY [--force]` | put back what oni's last change replaced, byte for byte; again for the one before (20 kept) |
| `oni playlist check LOBBY` | the checks below, then the running server's own, without changing anything |

Settings (`setting=default` takes one back to the game's own, which removes the key): `sprint=off|unlimited|stamina`
(also on/off), `sprint_speed=110..200` (percent; unlimited or stamina), `sprint_seconds=1..30` (stamina),
`weight=1..100`, `players=` and `recommended_players=` (`8-16`, `12+`, `4`), `teams=on|off|default`, `name=TEXT` (1-48),
`player_size=25..300`, `movement=map|halo3|reach`, `shortcuts=on|off`, `anti_cheat=on|off`, `team_voice=on|off`,
`auto_teams=on|off`. The file's own keys are accepted too (`sprint_speed_percent=170`). The library commands (`oni
playlist list|show FILE|save|use|single|delete`) are unchanged: a word ending in `.json` is a library file.

**Safety.** Every save: (1) the helper's own checks, ported from the fleet's content check and the game's readers by
version (below), each problem named by game (*game 3 (Valhalla / Slayer): sprint speed is a whole number from 110 to
200%*), duplicates judged as the server does (a stock map by title or file name is one map, *Team Slayer* is Slayer in
teams, a different world is a different game); (2) on a running lobby, the server's own check (`dedicated playlist show` on a hidden copy, as F3 PLAYLISTS
does); (3) a copy of the file before it to `.oni-backup/<time>-<name>.playlist.json` beside the lobby's settings (20
kept), the file written atomically, owned like its folder, and the change journaled (`.oni-backup/playlist-undo.json`);
(4) on 0.9.18+ the server's reload answer read back: *applied from the next vote*, and a refusal puts the file back.
UNDO is refused when the file changed since oni's change, unless `--force`. Edits share the lobby lock with add /
remove / restore, and a file changed while an edit was being made is not overwritten. Logged as `ibigs-oni:
playlist ...`. A lobby that plays one map (or several playlists by lobby size) is told so, with the way to a playlist.

**Version gates** (the lobby's container image label; unknown = show only, "start it once"):

| key | where | type / range | first version |
|---|---|---|---|
| map, game, name, weight, teams, options, rules, world, anti_cheat, voice_team_only, base_map, preview_image | every game | weight 1-100 (0 = never by itself from 0.10.5); teams true/false | 0.10.0 |
| players, recommended_players | stock games 0.10.1, saved maps / game types 0.10.2; the playlist's own 0.10.1 | 1-128, `8-20`, `12+`, `16` | 0.10.1 / 0.10.2 |
| start_rule, start_wait_seconds, start_at_limit, spawn_hold_seconds | stock maps with built-in game types only | | 0.10.9 |
| auto_teams | stock maps with built-in game types only | true/false | 0.10.11 |
| halo3, objective_look | stock maps with built-in game types only | | 0.10.12 |
| world: sprint, sprint_speed_percent, sprint_stamina_seconds, player_scale_percent, exposure, atmospheric_fog, shortcuts_off, physics | every game | off/unlimited/stamina; 110-200 whole; 1-30; 25-300; 0.1-4; bool; bool; halo3/reach | 0.10.0 |
| world: riders_carried, vehicle_models | every game | | 0.10.11 |
| vote_seconds | the playlist | 5-120, or seconds by lobby size | 0.10.0 |
| vote_choices, vote_veto | the playlist (its own counts over the lobby's) | 0 or 2-7; true/false: checked, never written here (the lobby's own: F12 → Lobby settings) | 0.10.13 |
| a playlist-wide world, sprint true/false | | | not in a released version: never written |

"Stock" = one of Halo 3's 27 maps (title, file name or ID, or a `workshop:` base map) with a built-in game type
(`Team Slayer` too); anything else may be a saved map or game type, which 0.10.12 reads with a narrower reader that
refuses the stock-only keys. On a saved game type, game options are numbers or a choice's name, never true/false.
The format (how sprint and the world block are written) lives in ONE table in the helper (`PLAYLIST_FIELDS`,
`PLAYLIST_FORMATS`): when a released game version merges an entry's world over the saved map's, or takes a
playlist-wide world, that table gains a row and nothing else changes.

## Add a lobby (0.9.0+ibigs.36)

**Add a lobby: F7 → ADD LOBBY (A).** A customer had trouble adding a new server: first boot (and `setup`) made the
lobbies once, and the console only offered START / RESTART / STOP / REMOVE / RESTORE. F7 now has an **ADD LOBBY  A**
button (green) on the row with REMOVE LOBBY; the hint line says "A add", the F1 help (`?`) has an F7 page, and the
F12 getting-started checklist ends with "Add a lobby: F7 → ADD LOBBY (A)".

- Pressing it asks the helper what would happen (`oni add --check --json`): the new lobby's name, its port and
  join address, and the plan's room after it. A name is asked (the default, "IBIGS Halo 3 Server N", is filled in),
  then a confirmation; then `oni add --yes --no-wait --json -- NAME`, the same STARTING / ONLINE follower as START, and
  F7 again with the new lobby picked and its join address on top. The console's other screens list the servers it
  opened with, so the note says to reopen the console to see the new lobby there.
- When adding isn't possible the button still shows; pressing it explains why in plain words and what to do (remove
  a lobby you don't use, or upgrade the plan). Nothing is added.
- `oni add ["Name"] [--yes] [--json] [--no-wait]` / `oni add --check`, and `a` in the plain `oni servers` menu: the
  next free name h3-NN (a removed lobby's name stays reserved while it can be restored); its own folder with first
  boot's dedicated.toml defaults (16 players, Valhalla / Slayer, `admins = []`: nothing copied from another lobby);
  the next port pair of the server's block (`/etc/ibigs/assignment.json` `reclaimer_port_start`..`ports[1]`) that no
  lobby's settings use (running, stopped, or removed and still restorable) and nothing on the machine listens on;
  the compose service copied from an existing lobby (the image most lobbies use, its limits and mounts) with its own
  folders, host name and role label. compose.yaml is copied to `.oni-backup/<time>-before-add-<lobby>-compose.yaml`,
  the new file passes `docker compose config` before it replaces the old one, and any failure (the check, the write,
  or the first start) puts it back byte for byte and removes what was made. Logged as `ibigs-oni: add ...`.
- Refused, changing nothing: the plan is full (the budget `ibigs-lobbies` and setup use: 0.6 core per lobby of up to
  16 players and 1 core above, 2 GiB each plus 2 GiB, upload players x 0.7 + 20 Mbit/s each within 80% of 250, and
  2 ports each; each existing lobby counted at its own player limit, the new one at 16. All-16-player plans: Good 2,
  Better 5, Best 6, Pro 3, Pro Max 6), no free port pair, less than 2 GiB of memory free, leftover settings under the
  next name, or another add / remove / restore still going on (they share one lock). The console passes the lobby and
  port it showed (`--expect=h3-NN:PORT`), so a different one is never added silently.
- Names are written as TOML strings (emoji and accents work); control and text-direction characters are refused.
  An interrupted add (Ctrl+C, a closed window) is undone before it stops.
- RESTORE (and `oni restore`) now also stays within the same budget: a lobby comes back only if it fits next to
  the ones there.
- Without Halo 3 installed yet, the lobby is added but not started (F7 → START once setup has installed it).
- The restore button's label is now RESTORE LOBBY (N), so ADD, REMOVE and RESTORE fit one line each at 80 columns.
- **+ ADD SERVER** on a customer console asks first: a lobby on this server (opens F7 for ADD LOBBY) or a server on
  another machine (the setup screen, which there says so, names no settings file and points at F7 → ADD LOBBY). A
  customer opened the setup screen wanting a new lobby, and saw its title line garbled: the setup screen now draws
  itself again 0.5 s and 2 s after it opens.

## Server list visibility and Stats & EXP (0.9.0+ibigs.34)

A hosting customer was asked to take his server off the public list, and the console had no way to do it.

- **F12 → Lobby settings** has two more rows, per lobby: **Server list** (Listed / Hidden from the server list,
  friends can still join by address) and **Stats & EXP** (On / Off for this server). Only a row whose choice changed
  is sent.
- The IBIGS `oni` helper does the work, the same way as the other lobby settings: `oni settings LOBBY hidden=true`
  or `report_games=off` writes the key into that lobby's own `[[server]]` block (which wins over `[defaults]` and the
  environment; going back to the game's default takes the line out again, so an older game version never meets it), keeps a backup, checks the file still reads back the same apart from that key, and reads the
  server's own reload answer. A server that refuses gets its file put back. Short forms: `oni visibility [LOBBY|all]
  hidden|listed` and `oni stats [LOBBY|all] on|off`; with no value they show each lobby. `oni doctor` names a
  lobby that is hidden or has Stats & EXP off, with the command to undo it.
- **Game versions.** `hidden` exists from Project Reclaimer 0.10.0 and applies at once on a live reload; players
  who have the address still join. `report_games` exists from 0.10.11 and applies from the next game; a 0.10.10 or
  older server refuses a settings file that names it, so the helper reads the version of the lobby's container
  first and refuses politely on an older one (or when it can't tell). The console shows a row only when the helper
  says the server can take it, and says why otherwise. `stats_server = "off"` (the whole machine) can't be undone
  per lobby; the console says so.

## Custom content on Project Reclaimer 0.10 (0.9.0+ibigs.30)

**What was wrong.** Up to 0.9 a server's `maps` and `modes` replies named every variant it could load. From 0.10 they
name the base maps and the built-in game types only (38 and 11 on a stock server). The console showed what the server
said, so every Forge save, map variant and custom game type disappeared from SELECT MAP, SELECT MODE, ONE MAP + MODE
and the playlist editor, and a ReclaimerForge install ended with "installed, but the server doesn't list it yet". The
server itself was fine: it still had the files and played them from playlists.

**What the console does now** (`local_content.py`). When a server is 0.10 or later, its reply names no variants, and
the console runs where the server's files are (`content_dir` set, no `ssh`, no `url`), it reads the folders the
server's own content library reads and adds what it finds:

| Where the file is | Listed under | The reference sent to the server |
| --- | --- | --- |
| `content_dir`/`Maps`, `content_dir`/`Game Modes` (any depth, not `Deleted`) | ReclaimerForge downloads (a `Forge` folder or an installed listing), else Your content folder | its path inside the content folder, e.g. `Maps/Forge/Pit Stop.json` |
| the game folder's `halo3/map_variants`, `hopper_map_variants`, `game_variants`, `hopper_game_variants`, and Reach's two game variant folders: `.mvar` and `.bin` | Halo 3 & Matchmaking variants | its file name, e.g. `default_guardian_012.mvar` |
| the same game folders: a `.json` file (someone uploaded it there) | Your content folder | its file name |

Those are references 0.10 resolves (a content folder file by its path first, a game folder file by its file name), and
the same ones a 0.9 server used to give. Checked against a real 0.10.2 server with its own `dedicated check`.

The game folder is the folder named `game` beside `content_dir` (how IBIGS customer servers are laid out), or
`game_dir = "..."` in the server's `[[server]]` block or `[defaults]`.

**Limits.**
- A `.json` file shows its own title. A `.mvar` or `.bin` file shows its file name (`default_guardian_012`), not the
  title a 0.9 server gave ("Guardian"): the console does not decode Halo's variant files.
- A file the server would refuse (an old game type with a setting 0.10 dropped, say) is still listed; the server says
  why when it is asked to load it.
- A server reached over `ssh` or a `url` is listed as the server reports it, base maps and built-in game types only.
- At most 4,000 files are read per list; a file's title is read again only when the file changes.

## SHARE / JOIN address on F3 (0.9.0+ibigs.29)

A customer posted the sitrep's UPLINK line as his server's address. That line was the console's own RCON connection
on the same machine (127.0.0.1), and the address players join was hidden under the redaction blocks.

- **SHARE / JOIN** leads F3's sitrep: the address players join at, the server's own `public_address:game_port` from
  its status (what the master lists). When the server reports a local address (no `public_address` set), the line
  gives the port to use with your public IP instead; `RECLAIMER_DEDICATED_PUBLIC_ADDRESS` in oni's environment fills
  in the host then. The port is always the game port the server reports, never the RCON port.
- **c** on F3 copies it; Ctrl+Y lists it as "Share / join address"; Ctrl+P has "Copy the share / join address".
- **CONSOLE LINK** replaces UPLINK: the RCON address, dimmed and marked "RCON · not for players", then the version.
- Customer console: the share address shows from the start. x still toggles all addresses; once hidden (for a
  stream), the share line is hidden too and c won't copy it. Player IPs stay hidden by default, as before.
- The help (?) and the getting-started checklist name the share address.

## Host key sign-in, CONSOLE FULL (0.9.0+ibigs.28)

A Reclaimer server takes 4 RCON tools plus one spot kept for its own machine. On a busy server the 4 fill up
(bots, automation, a second console) and oni was turned away with what looked like a wrong password.

- **Host key:** the server writes `rcon-host.key` into its data folder at each start. When oni runs beside the
  server (customer VPS), the `oni` wrapper tells it where that folder is (`host_key_dir`) and oni signs in with the
  newest key, taking the machine's own spot. A stale or missing key just means a normal sign-in.
- **CONSOLE FULL:** a full server now shows "CONSOLE FULL: the server already has 4 tools connected" and oni retries
  every 15 seconds or more until a spot frees up.

## Halo 3 file check and the IBIGS hold list (0.9.0+ibigs.27)

Every ReclaimerForge download, Steam Workshop item and file in the Upload folder is checked before it is installed:
only Halo 3 maps, game types, map variants, playlists and their known companion files pass (`h3check`). A Forge
release that fails is reported to IBIGS, which downloads it again and runs the same check; if it fails there too,
the release goes on the public hold list that every console reads before installing, and IBIGS operations are
alerted. Held releases can't be installed until they are reviewed and released.

## Fuzzy search, Check & fix (0.9.0+ibigs.26)

- Every search box tolerates typos and swapped letters; the Forge catalog sweep finds near matches too.
- **F9 → Check & fix** runs `oni doctor`: settings, permissions, the Upload sorter, the Forge key and the tenant's
  expired-password trap, with fixes where it can make them.

## Big Workshop mods install again (0.9.0+ibigs.25)

`oni workshop add` of a very large item (many GB) died mid-install: the wrapper's `priv()`
ran every privileged command with a 30-second timeout, which the `cp -a` of a many-GB tree can't meet. `priv()`
now takes a per-call timeout (still 30 s by default) and the workshop install steps get 3600 s, matching the
console's own workshop budget. Wrapper-only change; no console behaviour changes.

## One-click deploy, live status words, one boot animation (0.9.0+ibigs.24)

- **DEPLOY (p) on F6:** install the selected Forge map or game type if needed, wait for the server to list it
  (0.9.18 picks new files up within seconds), end the game and put the players on it: a map keeps the current
  game rules, a game type keeps the map. LOAD NOW and the post-install words now wait for the live pickup too,
  instead of telling the operator a restart is needed.
- **The Superintendent narrates:** while anything runs, its words say so, live: "Installing X on h3-01 ·",
  "Deploying…", "Waiting for h3-01 to pick X up…", "Starting…". `working()` / `working_done()` are there for any
  flow to use.
- **The pick survives a server switch:** choosing another station no longer resets the Forge catalog's selected
  row, so "pick a map, pick the server, press p" works in that order.
- **One boot animation, the user's pick:** "full" now plays the Halo archive alone and "quick" the clearance
  splash alone, never both in a row. The palette command switches between them (first run still shows the long
  one once); any key or click skips either, as before.
- **F7 fits small windows:** the lobby table scrolls (its own box, 30% of the window at most) instead of pushing
  the buttons off a 24-row terminal.

## Remove a lobby (0.9.0+ibigs.23)

F7 → REMOVE LOBBY (D) / `oni remove h3-02`: stops the lobby, takes it out of compose.yaml and moves its folder (settings,
stats, bans, cache) to `.removed/<lobby>-<time>`, kept 7 days. F7 → RESTORE / `oni restore h3-02` puts it back,
stopped. Refuses the last lobby and a running lobby with players (or unknown players) unless forced after a warning.

## Progress you can see, lobbies that get the whole VM (0.9.0+ibigs.22)

- **Update progress (F9):** a game update shows step N of 5 (check, download, built-in modes, restart, back online),
  the elapsed time, the updater's own lines and each lobby coming back as STARTING / WAITING (with the server's
  reason) / ONLINE. F7 START/RESTART follows the lobbies the same way.
- **F7 tells the truth:** a lobby whose container runs but whose game server hasn't reported in is STARTING or
  WAITING (its start-up check failed; the reason is shown) instead of RUNNING ?.
- **Whole-VM lobbies:** older templates hard-capped every lobby at 0.85 x cores / lobbies and 2 GB (a Best VM's one
  running lobby got 0.85 of 6 cores). The wrapper rewrites compose.yaml once and lifts the caps on running lobbies
  live (docker update): every lobby may use all cores and all but 1.5 GiB of RAM.

## Project Reclaimer 0.9.18: changes apply live (0.9.0+ibigs.21)

Reclaimer 0.9.18 applies `dedicated.toml`, playlists and content while the servers run. On lobbies running 0.9.18+
(with `auto_reload` on) the `oni` wrapper no longer restarts anything to apply settings (F12), playlists (F3) or
roles (F8): it saves and reports the server's own answer ("applied now", "restarts by itself once nobody is on it",
or the refusal, after which the file is put back). After a Workshop install it triggers a reload so the mod is
picked up without a restart. `oni status --json` reports each lobby's `version` and `live`. Older lobbies keep the
restart behaviour. A `reload` control event refreshes the console's maps, modes and ballot.

## Beginner-friendly: settings, Workshop mods, checklist (0.9.0+ibigs.20)

From the first customer's evening, so the next one doesn't hit the same walls:
- **F12 SETTINGS & MODS** (customer console): lobby settings (name, player limit, players to start, map, game type)
  without touching dedicated.toml, checked first, restarted only while nobody's on; **Workshop mods**: paste a Steam
  Workshop link and it installs (signs in to Steam in the terminal when needed, then offers to sign out again);
  the installed mods list; and the getting-started checklist.
- **Getting started** pops up after the boot until the basics are done: Halo installed, a lobby running, answering,
  and named. It points at the one next step.
- **F7**: the picker starts on the first lobby (not ALL), RESTART leaves stopped lobbies stopped, and a failed
  start/restart shows the helper's whole explanation (a typo with its line, a missing mod, the last log lines).
- **F3** says why its buttons are greyed out (stopped or not answering yet: press F7).
- **Game types with host settings**: loading one whose saved "hosting" block disagrees with the server (player
  limit) warns first, naming the file and what to change.
- Dialogs scroll when the terminal is short, so their buttons are always reachable.
- `oni` wrapper: `oni settings`, `oni workshop add|list|remove`, `oni checklist`; a lobby log that says a mod map
  is missing comes with a Steam search link and the install command.

## Settings check before a lobby starts (0.9.0+ibigs.19, `oni` wrapper)

- START / RESTART (F7 or `oni start`) first checks the lobby's dedicated.toml: a Windows byte-order mark is removed,
  files a browser upload left root-only in that lobby's folder go back to the folder's owner, and a file with a
  mistake is refused with its line number (nothing restarts on a broken file).
- A lobby whose settings file is broken stays listed in F7, with the reason.
- About 10 seconds after a start, a lobby that already stopped or keeps restarting shows its last log lines.
- (The console code is unchanged from ibigs.18; this release carries the new wrapper.)

## Keyboard and focus fixes from the first customer (0.9.0+ibigs.18)

- Buttons show keyboard focus as inverted colours (was bold + underline, nearly invisible in the browser Web Console).
- Confirm boxes: ← → really move between ABORT and the action (the hint promised them; nothing was bound).
- F7 START / STOP: 0-9 pick the lobby (0 = all, numbers shown in the picker), S / R / X press START / RESTART / STOP,
  ← → move between the buttons.

## Fleet rules (0.9.0+ibigs.17)

F12 in the IBIGS fleet console opens FLEET AUTOMATION, with SWITCH, RULES, ROLES and DISCORD. It's the same rules
sandbox as the customers' F8, kept by the admin console (`/api/rules`) and run on every node by a `reclaimer-rules`
worker that uses oni-rcon's own engine, copied unchanged into `reclaimer_control/oni_rules/`.

- **SWITCH starts OFF.** While it's off, no node opens a connection for rules. While it's on, each node keeps one
  native console connection per eligible lobby (operator-enabled, running, fresh, RCON up, not on hold) as long as at
  least one rule is enabled. A refused sign-in is never retried for that process.
- **Rules see their own node's lobbies.** "Admins" means the fleet admin list plus the ADMIN role from ROLES.
- **Starting servers is refused on the fleet**, because lifecycle stays with the controller. Everything else works
  as on customer VPSes: say, tell, cancel a vote, shuffle, Discord, and the frame-rate triggers (from each node's
  `perf.lags`).
- **Saving** pushes the whole document to every node with the journaled `configure_rules` RPC. FLEET AUTOMATION
  shows each node's last answer, and history is read back from the nodes.
- **Webhook URLs** are sent once and only ever shown masked.
- **Engine refactor:** `schedule.py` holds the dependency-free pieces the engine shares with the jobs (cron, match
  boundaries, atomic JSON), so the engine runs on the nodes without the console's own dependencies. Server names in
  rules can be fleet lobby IDs such as `node-a-49178`.

## More rule building blocks (0.9.0+ibigs.16)

**WHEN:**
- a kill with a weapon ("sniper", "sword"…)
- first blood
- a player reaching N kills in a match
- a betrayal (rules can only talk about it)
- a server's frame rate dropping under N, or recovering to N

**IF:** the player's K/D this match (with a minimum number of kills), the day of the week, the server's frame rate
under N, another server's player count.

**THEN:** wait N seconds between steps.

New templates: First blood, Sniper shout-out, Lag alert (to admins and Discord).

Frame rates reach the rules through the service. Once a minute, and only while a rule uses frame rate, it reads each
lobby's `oni health-report`, the same source F10 uses.

The guides are also published on the website at ibigs.us/halo-3/lag and ibigs.us/halo-3/automation.

## Automation: rules, roles, votes and Discord (0.9.0+ibigs.15)

F8 on customer VPSes is now AUTOMATION. Its sections are RULES, SCHEDULES (the existing jobs), ROLES, VOTES and
DISCORD. The plain guide is [docs/AUTOMATION.md](docs/AUTOMATION.md).

**RULES** read as WHEN → IF → THEN and are built entirely from menus (`rules.CATALOG`).
- Triggers:
  - every spree count, every multi-kill (Double Kill to Killionaire), Killjoy, and Perfection or any other medal the
    server reports
  - joins and leaves, and `!commands`
  - votes, and match start, end and pre-match
  - a server going down or coming back
  - a server filling up or emptying, and player counts crossing a number
  - timers
- Conditions: player count, admin online (here or elsewhere), the player's role, map or mode, time of day, and another
  server's state.
- Actions: say on this, every, other or one server; private messages to the player, to every admin wherever they're
  playing, or to a role; cancel the vote; shuffle; start a stopped server; post to Discord.
- Messages fill in `{player} {server} {medal} {kills} {args} {down}` and more.
- Ten templates are included (spree announcer, `!admin` call, server-down pager, full-server alert and so on).
- TEST shows the exact steps without sending anything. History shows what fired.
- Limits: each rule has a cooldown and an hourly cap, and rules never send a server more than 20 messages a minute.

Rules run in `ibigs-oni-jobs` on the same RCON connections as the scheduled jobs. That is one connection per lobby
while any rule is on. The engine counts sprees and multi-kills from the native kill feed the way the fleet's
`medal_notices` does: by engine ID, betrayals and suicides earn nothing, and a game's sprees reset with the game. A
lobby stopped with F7 is "stopped", not "down".

Rules cannot kick, ban, mute or restart a busy server. Chat triggers nothing except a message that starts with a
`!command`: IBIGS moderates cheating, not speech.

**ROLES** (`e` on F1 opens it for the selected player):
- **ADMIN** is written to `dedicated.toml` `admins` by `oni roles apply` the next time the lobby is empty, with the
  usual backup and a re-read check. The lobby then restarts only if it is still empty. The service tries once a
  minute. Hand-added admins are kept; only IDs recorded in `applied.json` are ever removed.
- **VIP** can't be vote-kicked, starting now: a built-in rule cancels the ballot.
- **MOD** is stored until Project Reclaimer supports it.

**VOTES** sets each lobby's `votes` switch, applied the same way as ADMIN.

**DISCORD** walks through creating a webhook, takes the pasted URL (only `discord.com/api/webhooks/…` URLs are
accepted), offers a test post and shows the URL masked. Posts never ping anyone and are spaced 2 seconds apart.

## Frame-time chart and bottleneck (0.9.0+ibigs.13)

Under F10's FRAME RATE table, FRAME TIME charts the selected server's last 30 minutes, one column a minute. Each
column shows the average frame time, the longest frame (`╸`) and the 60 fps line. Strips under the chart show the
game thread's and wineserver's share of one core for the same minutes. The table adds GAME, WINE and BOTTLENECK, and
F3's SITREP adds GAME THREAD.

The game simulates on one thread (Wine names it MAIN_THREAD), and most of its system calls are round trips to
wineserver64, which is also single-threaded. A lobby therefore runs out of one core's speed long before the box runs
out of cores. On 2026-10-14, a busy fleet lobby fell behind with its game thread at 79% of a core, wineserver at
59% (about 36,000 round trips a second) and 0.1% waiting for a CPU. That is the two threads waiting on each other, not
host contention.

BOTTLENECK reads the kernel's scheduler counters for those two threads, comparing two reports.
- ONE CORE MAXED: the game thread runs 90% or more.
- GAME+WINE ONE CORE: the game thread and wineserver together take 130% or more of a core.
- HOST BUSY: the game thread spends 10% or more of its time waiting for a free CPU.
- CPU CAP: the container's CPU limit throttled it.
- NOT CPU: the server is slow, but none of the above applies.

A server that keeps up shows its game thread's HEADROOM. The first two verdicts are fixed by a faster core or fewer
players, not by more cores.

Customers get the counters from `oni health-report`, which reads its own lobby's threads from `/proc`. The fleet gets
them from the node agents' `threads` row.

## Server frame rate (0.9.0+ibigs.12)

F10 HEALTH has a FRAME RATE table: every server's frames a second, slowest first. It shows FPS NOW (the latest minute),
5 MIN (the average), WORST (the slowest seconds' average), LONGEST FRAME, PLAYERS, CPU (fleet: the lobby's share of one
core) and LAST SLOW. A server falling behind shows its frame rate on its card (`38fps 9/16`), and F3's SITREP has a
SERVER FPS line. When a server drops under 40 fps, the F2 feed says so once, and says so again when it has kept up for
3 minutes. These are feed messages only, with no banner or beep. The HOST box adds CPU LOAD.

The numbers come from the server's own log. It aims at 60 fps and logs each minute it spent under 54 ("Server falling
behind: under 54 frames a second for 58 of the last 58 seconds (29 on average, longest frame 125 ms) with 85
players"). A minute's rate is its slow seconds at their average and the rest at 60. That can slightly overstate a
fine second, but it never invents a slowdown. RCON and status.json carry no frame rate.

Customer VPSes need the matching `oni` wrapper, which ships in the same release. Its `health-report` now passes the
lag lines and says `perf=1`. An older wrapper's report shows `—`, not a false 60. The fleet console reads `perf.lags`
from each node agent's snapshot row. A node whose agent doesn't send them shows `—`.

## Content browser, playlists, copy and team moves (0.9.0+ibigs.11)

LOAD MAP+MODE, CHANGE MAP, CHANGE MODE, QUEUE NEXT, Forge's `l` and the playlist editor open one browser: a tree of
stock maps, mod maps, ReclaimerForge downloads (with title, version and author, grouped by folder), the content
folder, Halo 3 and Matchmaking variants, and saved and Workshop variants. The groups come from each reference's
shape, because the server's `maps` and `modes` replies only say map, mode or variant. Type to filter by name, author,
folder or file. Click NAME, INSTALLED, DOWNLOADS or RATING to order; click again to reverse. Where Forge installs are
possible, GET MORE FROM RECLAIMERFORGE lists listings not installed yet; choosing one installs it (confirmed, every
file checked) and then uses it once the server lists it. F6 orders the catalog by any column the same way (`o` next
column, `r` reverse). Forge's "load now" now matches installed files by name (`Game Modes/Forge/rf-<sha>.json`);
before, it always said the server didn't list them.

F3 PLAYLISTS (customer VPSes; a playlist needs 3 to 128 games, because the server's ballots offer three each time) shows the Playlists library (Forge downloads and your own) and what each lobby plays,
with filtering and column ordering. It makes and edits playlists; ADD GAME uses the browser, and weights, order,
copy and remove are on keys and buttons. It deploys to one lobby or all. The work is done by `oni playlist`
(`list|show|save|check|use|single|delete`), also usable from the shell. Before anything changes, the server checks
every game itself (`dedicated playlist show`, inside the running lobby). Each lobby gets its own copy in
`playlists/`, and `dedicated.toml` is backed up to `.oni-backup/` and re-read before replacement. Lobbies restart
only when asked, with F7's player checks; players are disconnected only by explicit choice. Forge's playlist copies
are never rewritten: edits are saved as copies in `Playlists/Oni`.

Ctrl+Y on any page or dialog copies what is selected: player ID, name, tag, clan, ban target, listing or version ID,
server address, any cell, the row, the whole table, or the feed. Addresses stay blanked while redacted.

F2 now follows the selected server; ALL SERVERS, or F2 again, shows every server. A team move reports the game's
verdict: the server's "Moving X to Red team." only means the request was accepted. The game can still refuse, for
example "Teams must stay even", "Players are joining or leaving" or "Already on Red team". Customer consoles show the
refusal from the event; the fleet console re-reads the roster for up to about 25 seconds.

## Customer VPS controls (0.9.0+ibigs.10)

Customers run `oni` in their VPS. F6 opens ReclaimerForge with provisioned access or their personal API-key override; F7 starts and stops their lobbies;
F8 edits persistent jobs; F9 checks updates and enables or pauses automatic updates. The console opens even when
every lobby is stopped. Fleet mode keeps its existing controls and never enables the tenant scheduler.

From 0.9.0+ibigs.10 customer consoles open with the same full boot sequence as the IBIGS fleet console every time
(`oni --intro quick` or `oni --no-intro` opt out). Enter, any other key or a click skips it.

Jobs support five-field numeric cron with an explicit IANA timezone, UTC-aligned intervals in minutes, and observed
match boundaries. Before-match broadcasts run when voting opens or loading begins; after-match broadcasts require
the native `finished` phase. Round breaks and reconnects do not invent completed matches. Team shuffles can run at
scheduled times or at match start, after a fresh check that the server is playing. No arbitrary shell jobs are accepted.

The `ibigs-oni-jobs` service runs independently of the terminal as a local system service. Its fixed maintenance
actions run as root so an expired interactive login cannot prevent scheduled updates. Configuration and the last 100 outcomes
live under `/srv/ibigs/automation`, readable by `ibigs-admin`. No game password, Forge key or player roster is stored
there. Jobs are claimed durably before execution; an uncertain reply is never retried. Missed occurrences are skipped,
and repeated local times during a DST fold are not replayed. Stop, restart and game-update jobs use the existing
occupancy checks without force. New-client images enable automatic console and guarded game updates; existing preferences are preserved. Console updates use the signed private IBIGS channel;
game updates pin the official image digest and retain rollback support. `oni jobs list`, `history`, `add`, `pause`,
`resume`, and `delete` provide the same schedules from the shell.

Install `hosting/template/addons/oni-jobs` from the IBIGS provisioning kit once on each enrolled VPS. A bundle update
alone does not install that system service. After a console release changes, the idle worker reopens itself on the new
release. Existing jobs, Forge preferences and stopped lobbies remain intact.

On the fleet console host, run `oni-rcon` (alias: `reclaimer-console`). `oni-rcon --list` prints the inventory.

The IBIGS palette keeps Oni's amber/cyan theme with brighter labels, team colours and status text. Selected rows use a dark blue background so names and values remain readable. Disabled controls retain legible grey labels; they remain disabled. The active tab and keyboard focus also use weight or underlining, so colour is not the only cue. Reopen the terminal after an update to load the new palette.

The optimized 0.7.0+ibigs.2 build opens panels and dialogs in place and reserves scrollbar space. Numeric player columns keep their width as scores change. Decorative motion defaults off; an explicit `TEXTUAL_ANIMATIONS` environment setting is still respected for the remaining optional effects. The Superintendent still reacts to events, and its unchanged picture is reused.

The terminal retains 1,000 recent event entries, at most 1,000 rendered lines per log, and 200 command-history entries. Logs waiting for their first layout are bounded too. This limits local UI history; authoritative server and controller logs are unchanged. Unselected fleet lobbies release native detail caches on the next registry refresh. Only a new shared snapshot starts overview work, while selected player/status details keep their three-second poll. Hidden panels paint their latest cached state when opened, and a disconnect disables selected controls immediately.

An offline 200-lobby/32-player benchmark compared the initial 0.7 integration with this optimization: idle process CPU over 20 seconds fell from 1.230 to 0.389 seconds; fetch workers from 4,000 to 206; native player reads stayed at seven. After 5,000 synthetic hidden chat events and opening the log, RSS fell from 108.1 to 87.4 MiB. These are synthetic measurements, not a live capacity guarantee. Reduced retained history and disabled decorative motion contribute to the savings. The former pre-layout log queue grew beyond the visible line limit; both raw and deferred retention are now bounded.

The private fleet mode discovers the fleet's nodes from the existing controller. It refreshes the registry every 15 seconds, includes dynamic lobbies, and marks retired entries. Search names, maps, modes, ports or `@tags` with Ctrl+F. Sort by player count (default: most first), fullness, capacity, name, node or attention needed. Filter by node and state; F7 focuses sorting and F8 focuses state. Filtering never silently changes the selected command target. Ctrl+P opens the lobby palette. F1 shows players, F3 game operations, F4 bans, F5 RCON, F6 container operations, and Ctrl+B selects a broadcast scope. In F2 chat, type `@swat Hello everyone` or `@swat @snipers Hello everyone`. In F5 use `@swat say Hello everyone`. Multiple tags target the union once per lobby; tags match the complete rotation, not only the current mode. `@all` sends to every fresh running lobby. Unknown tags and stopped/stale targets receive no messages. `oni-rcon --tags` lists available tags.

An empty running lobby remains online, including when native RCON reports `no_game`. `Standby spare — intentionally stopped` means optional dynamic capacity that the controller currently wants stopped. An operator hold, an unexpectedly stopped server, a retired registry entry, and stale or unavailable telemetry have separate messages. Use the live inventory for current counts. Restart the terminal UI to pick up a new terminal image; game servers are unaffected.

**ReclaimerForge:** F9 opens the authenticated, cached fleet catalog, including thumbs-up/down votes, coauthors, recent download history, release notes, and the timed collections under FAVOURITES. Missing collection support is reported explicitly; an empty current collection is not inferred from an unavailable feed. The fleet view shows the provider's reviewed catalog without exposing its API key or permitting downloads or live playlist changes from the terminal. The managed controller owns those operations. In customer VPS mode, run `oni` and use F6 for Forge. Provisioning supplies a private customer key command; a customer may save a personal key override in their persistent Forge configuration. Releases and assets are pinned; downloads must pass size and SHA-256 checks. New content is staged without overwriting earlier versions. Shell-string credential commands and unrestricted download hosts are disabled; an approved argument array can read the provisioned local credential. Customer mode supports local round recording; fleet recording remains disabled until native event delivery is available.

**Superintendent:** the sidebar includes the upstream status face. Customer/direct RCON mode reacts to the real event feed, with redacted addresses and reduced-motion support. The fleet console receives bounded findings from independent, read-only node observers through the private authenticated operator API. F11 shows findings and observer coverage; the managed adapter still does not stream the full native feed into F2.

**Join-time ping:** the player table and dossier can show the latency recorded when a player joined, using an optional direct/SSH log reader. It is not live ping or packet-loss monitoring. The fleet console has no game-log access and shows `—` for unknown ping. The automatic customer lobby configuration does not enable it; an operator can supply a private manual configuration with `ping_log = ["tail", "-F", "/srv/reclaimer/logs/{port}.log"]`, existing log-read permission and their server entries. Run `oni --config /absolute/path/to/oni-rcon.toml`; do not edit the generated lobby list. Shell strings and shell expansion are disabled. SSH readers require a trusted host key and POSIX host with `setsid`. See the [configuration examples](README.md#player-ping).

**Filter players:** press **Ctrl+G**, or run `oni-rcon --find-player "Player Z74"`. Every term must match the same player row, across name, service tag, clan tag, team, ID, server, node and port. Matching is partial, Unicode-normalized and case-insensitive; quotes keep phrases together. Use `name:Player tag:Z74`, `node:node-a`, or `@Z74` for an exact service-tag match. Results show Player, TAG, Clan, Team, Server, Node, Port, Player ID and Seen. Missing native details display `—`; coverage reports how many occupied rosters have current tags. The filter includes every current server regardless of the main list's filters. Duplicate names remain separate. Selecting a result verifies its full player ID before opening the server; filtering never moves, messages or moderates players.

**All servers:** RESET clears server/node/state filters and shows all current registered lobbies, including empty games, dynamic copies, Forge workspaces and stopped spares. Retired entries are available through the Retired filter instead of cluttering the default list. Registry changes refresh every 15 seconds; Ctrl+R refreshes immediately. The count distinguishes visible current servers from the complete current inventory.

Container operations use the existing generation/configuration checks, capacity admission, journal, and occupancy protection. Apply waits for a continuously empty lobby. Force is disabled in this terminal. Game-changing RCON commands require a confirmation; ordinary moderation can intentionally affect players. Fleet broadcasts are one audited batch. Raw commands target one selected lobby.

The terminal reads shared fleet counts. Player filtering uses an authenticated directory cached for five seconds. Locations come from native status files; tags, clans and teams come from an on-demand native cache lasting at most 20 seconds. Empty lobbies are skipped. A six-second per-node budget, a 16-read ceiling, shared locks and authentication backoff bound collection. Typing filters only local results. Failed detail reads preserve name/ID locations and explicitly reduce tag coverage. Opening a result adds one native identity check. The terminal never mounts Docker's socket, SSH keys, game directories, or game RCON passwords. Its only credential is a private management token. The backend accepts that token only on loopback. Native reads are bounded, serialized per node, and stop retrying rejected authentication until the process/settings change.

Fleet mode does **not yet stream native chat or kill events**. The Intercepts panel currently shows management connection events, and medals derived from native kill events are therefore unavailable. Upstream direct-RCON mode retains that implementation for future integration. The join-password button is disabled; persistent settings belong in the managed server configuration. This is not a public portal.

The container is built locally as `ibigs/reclaimer-terminal`, uses an immutable image tag, runs unprivileged with a read-only filesystem and resource limits, exposes no ports, and removes itself when the terminal closes. Existing sessions keep their original image when the launcher is updated.

The 0.8.1 integration includes the upstream Halo archive and larger Superintendent. Reduced motion remains the IBIGS default. Run `TEXTUAL_ANIMATIONS=full oni --intro full` to enable the archive; `--intro quick` and `--no-intro` select shorter startup. The customer wrapper keeps automatic lobby discovery when `--intro` is supplied. Boot preferences persist separately from the customer Forge key.

## Source and maintenance

Based on [viik2k/oni-rcon](https://github.com/viik2k/oni-rcon) through release [0.9.0](https://github.com/viik2k/oni-rcon/releases/tag/v0.9.0), upstream main commit `10fe552c81e48e2a4c41d377a07e566ef0edc564`. Runtime `0.9.0+ibigs.10` is packaged as a hash-pinned patch over maintained merge `2b8e1dc92389ff9fd873d8753a664ea72ef2d18c`. It builds on the reviewed 0.6 integration and retained fixes at `47410c1286fe1a95a158073230d762c00d3127ff`. Signed manifests identify the immutable deployment artifact. Copyright (c) 2026 ibigs, LLC. GPL-3.0-or-later. The upstream MIT notice is in NOTICE. Customer bundles include full corresponding source and licenses. Repository: https://github.com/ibigsnet/oni-rcon.


Upstream self-updating binaries are disabled in code. Updates require source review, the test suite, a pinned dependency audit, a new image tag, and a launcher update. Build using `Dockerfile.ibigs`; `requirements.lock` pins all runtime dependencies and hashes. Keep one prior image for rollback. Do not copy an upstream release executable over the maintained build.

Historical 0.4 deployment validation on 2026-10-09: 74 console tests passed, including Forge schema, credential isolation, download checks, terminal control-character handling, and fleet/customer UI behavior. Live checks covered all five nodes, the F9 catalog, and rejection of unauthenticated catalog requests. An isolated customer clone passed the offline installer and three-lobby localhost RCON test; the test VM and ISO were removed. That deployment used `ibigs/reclaimer-terminal:2026.10.09.3`; source review alone does not change an installed launcher. No production broadcasts, bans, kicks, stops or restarts were used as UI tests.

The 0.6 integration preserves actual Forge schema aliases and sequence ordering while keeping withdrawn releases visible and unselectable. A stale catalog cannot override a known withdrawal, and a manifest explicitly marked withdrawn or draft is refused. The state file accepts earlier singular withdrawal records and tracks several withdrawn versions of the same listing across separate customer lobbies. Each affected lobby must move off its withdrawn release before that release's warning clears. No content is removed, reloaded, or restarted automatically by these warnings.

The 0.6 source validation covered 127 upstream and maintained test cases, including timed cached favourites, missing-cache behavior, vote sorting, multi-version withdrawals, small-terminal layout, F9 catalog alongside F6 lifecycle controls, player search and target preservation, download validation, and terminal credential isolation. Client publication and installation use the separately maintained IBIGS update channel; the application never replaces itself with an upstream release binary.

The 0.7 integration limits sidebar redraws to visible cards, fixes Operations at 80 columns, shows the correct ban moderator and adds optional join-time ping. IBIGS adapts card visibility to sorting and filtering, preserves the selected command target, and correctly registers new dynamic lobbies. Focused regressions cover these behaviors and log-reader process cleanup; combined-suite and container validation belong to the release record. An installed launcher changes only when its separately reviewed image is promoted.

## Customer lobby controls

The customer console includes F7 and a sidebar button to start, stop or restart this VM’s lobbies through the local `oni` wrapper. It shows players before confirmation and defaults to abort. Occupied or unreadable lobbies require a second explicit disconnect confirmation. If an empty lobby gains players before the helper’s final check, the operation stops and asks you to reopen F7 to review occupancy. The panel fits 80-column terminals. This local customer helper does not add Docker access or power controls to the fleet adapter.

## 0.9 Health and startup

Fleet console: `oni-rcon` opens the boot sequence and fleet. `oni-rcon --no-intro` skips it; `TEXTUAL_ANIMATIONS=full oni-rcon --intro full` shows the upstream Halo archive. Ctrl+P exposes the boot preference. Preferences persist under the terminal's dedicated `state` directory; existing sessions retain their installed image until closed.

F10 in the fleet console shows every node's cached host CPU, free RAM, RX/TX throughput, telemetry age, container start/restart counters and Docker OOM flags. One shared read covers the fleet every 15 seconds. It does not read native worker crash logs or report a blue-flame workaround as installed. The event list covers container changes observed while the console is open, not a historical incident archive. CPU is the host fraction, and network rates are host measurements, not a game tick-rate measurement. Stale readings are marked explicitly. Health refresh and appearance cannot change the selected command target.

Customers use `oni`, with F10 for the local upstream crash-log reader; F7 power, F8 jobs and F9 updates remain available. An alert occupies a reserved line so showing and dismissing it cannot shift panels. Exit 137 without Docker OOMKilled is retained as an exit code, not labeled a proven memory kill. The separate source patch and its SHA-256 accompany the customer bundle and are applied by the provider build script before offline packaging.

## Fixed sidebar and public identity

The Superintendent and connection status are docked at the bottom of the sidebar. The server list has its own bounded scroll area; filtering, sorting, adding dynamic lobbies and moving between tabs cannot push the footer off screen. Customer F7/F8/F9 controls are included in the space budget. This changes layout only, without additional polling.

The fleet display label is `IBIGS Admin`. Direct/customer RCON defaults to `Administrator`, preserving explicit `--by` or private configuration overrides. The fleet console sends actions through the authenticated management API and node-local Source RCON; it does not send the terminal label with moderation commands. The controller retains its authenticated actor in private audit records.


### Superintendent findings and alert acknowledgement (0.9.0+ibigs.7)

F11 or clicking the Superintendent opens the last hour of observations (up to 200).
The shared alert row includes CLEAR ALL ALERTS; Ctrl+L works even in a text input.
Acknowledgement clears all unread counts, pulses, banners and toasts, including
filtered stations. It preserves report history and current health conditions.
New observations can alert again. Acknowledgement is local to the open console.

Reports include three kick-vote starts against one target within five minutes,
two vote starts in each direction for a vote fight, five kills against at least
three opponents within ten seconds, native anti-cheat flags, and player requests
for review. Twelve timestamped kills against six opponents in three seconds is
a review flag with alternative explanations, never a cheat verdict. No detector
issues moderation commands. Perfection requires an explicit native medal event;
partial-match kills/deaths are insufficient. Windows reset on disconnects, feed
gaps and phase changes. Replayed or stale timestamped events do not count.

Customer observations run while the console is open. The fleet console uses independent,
read-only node observers and the authenticated /api/findings operator route.
Coverage distinguishes connected occupied lobbies from unavailable observers.
The observers keep only bounded findings, not player addresses or fingerprints.

Fleet player search supports one name edit for 4–7 characters and two for longer
names, including adjacent transpositions. Exact/substring matches rank first;
approximate names are labeled in the results. Tag, ID, node and other structured
filters remain strict, all terms apply to one player, and stale rosters are
excluded. Server selection still revalidates the exact player ID.


### Match controls and actionable findings (0.9.0+ibigs.8)

F1 shows End round and End match above the roster. F3 retains map, mode, queue,
team and vote controls. Confirmations name the target server, map, mode and player
count. The command target remains the confirmed server if selection changes.

Notifications have an Open server / player link. F11 supports clicking a report,
Enter to open it, and separate server, subject and reporter links in the evidence.
Opening a report refreshes the roster and matches the full public player ID.
Unresolved names, duplicate names, disconnected servers and departed players leave
no player selected. Server filters are reset when needed to reveal the target.
Only navigation/read requests occur; moderation always remains a separate action.
Legacy clients still receive the original report schema; link metadata is additive
at the private response level. Stored metadata excludes addresses and fingerprints.

Kill-count heuristics are disabled for Infection, Fat Kid and SWAT, including SWAT
lobbies whose engine mode is Slayer. Mode/map changes clear partial kill windows.
Other modes retain highlights with a five-minute per-player and one-minute per-server
cooldown. Explicit native medals, native anti-cheat flags and vote-pattern reports
are unaffected by the mode filter. A native flag or player accusation is not proof.

Chat uses conservative English request/allegation rules instead of keyword matching.
Examples: “need an admin”, “looking for help”, “please kick Player”, “Player is cheating”.
Ordinary game-mod talk, command tutorials and negated accusations are excluded.
Repeated topics across speakers wait two minutes; each speaker/category waits one
minute. Phase changes and reconnects reset evidence windows but keep cooldowns.
Evidence retains the original request for review. No external language service is used.


### Conversation context (0.9.0+ibigs.9)

Review findings now include player chat from the same lobby: at most 20 messages in the
120 seconds before the finding, the triggering message when applicable, and at most 20
messages in the following 120 seconds. The alert is immediate. Follow-ups update the
existing finding without re-alerting or undoing acknowledgement, including chat requests
whose duplicate notifications were suppressed. Kick-vote patterns and native flags also
receive context. Server-channel automated announcements are excluded.

F11 labels BEFORE / TRIGGER / AFTER, timestamps and channels, and links speakers through
the same exact-ID roster check. EXPAND hides the report list to make room for reading;
SPLIT VIEW restores it. New messages preserve the evidence scroll position. Ambiguous
pronouns are not roster targets. Connection gaps/restarts close pending conversations
with an interruption notice; round changes keep chat continuity. Context begins only
when the observer/console has a live feed, so earlier messages cannot be reconstructed.

The existing 200-finding / one-hour retention remains. Ring buffers, text lengths and
follow-up windows are bounded. Fleet context is an additive authenticated response field;
older clients continue receiving the original report schema. A byte budget keeps responses
under the terminal ceiling, prioritizing recent conversations. Already-received context
is never discarded by an older or budget-limited poll. No external language service is used.
