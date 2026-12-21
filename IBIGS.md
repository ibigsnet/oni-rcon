# Running the terminal on your own server

Start with `uv sync --frozen` and `uv run oni-rcon --demo`. To connect to your server,
run `uv run oni-rcon` and follow the setup screen. Keep RCON on loopback and use SSH
for a remote connection. See the [connection guide](README.md#connect).

The public source contains the console. You can use direct RCON without installing
a management service. The following integrations are optional. Configure them locally
and keep your settings out of version control.

## Choosing the controls you need

| Control | Requirements and behavior |
| --- | --- |
| F3 · Share | Uses the address the game reports. An operator can supply a public address for a server behind NAT. |
| F7 · Lobby controls | A compatible helper handles start, stop and restart. Check the lobby and connected player count before confirming. |
| F8 · Automation | A scheduler and a private state directory support [rules, votes and notifications](docs/AUTOMATION.md). |
| F9 · Updates | A configured helper checks for updates. When a different release is installed, Restart reopens only the terminal. |
| F12 · Lobby settings | With a compatible game and helper, choose two to seven voting choices or random selection. You can include or remove None of the Above. |
| F12 · Playlist | On a managed server, choose games, adjust their weights and player counts, and review the list before saving. |
| F12 · Bots | With a compatible DJ helper, choose local music or player requests. The server must support the selected feature. |

### Music and moderation

Use music you have permission to play. With requests enabled, players use `!dj` with
a song title or link, `!songs` for the queue, `!playing` for the current track,
`!dj undo` to withdraw a request and `!skip` to vote. Use `!dj help` in game for details.

The auto-kick toggle starts off. With it off, a skip vote only changes the song.
A helper that supports moderation can expose the toggle while requests are active.
The console asks for confirmation before changing this setting. Older helpers keep
their existing controls.

## Operator configuration

| Setting | Purpose |
| --- | --- |
| `ONI_PUBLIC_ADDRESS_FILE` | Optional text file with a single `PUBLIC=203.0.113.10` line. Replace the example with your public game address. |
| `ONI_JOBS_DIR` | State for rules and scheduled jobs. Defaults to the current user's local state directory. |
| `ONI_WRAPPER` | Absolute path to an operator-installed console helper for scheduler actions and terminal restarts. |
| `ONI_CURRENT_LINK` | Optional symlink to the selected release directory. Restart prompts require both this link and an executable console helper. |
| `ONI_MANAGED` | Set to `1` to enable the managed menus. This mode disables plug-ins. |
| `ONI_POWER_HELPER` | An executable that implements the lobby commands used by the managed console. |
| `ONI_GAME_UPDATER`, `ONI_CONSOLE_UPDATER` | Absolute paths to trusted, locally installed update programs. Scheduled updates without a configured helper stop with a message in the job history. |
| `ONI_FORGE_HOLDS_URL`, `ONI_FORGE_REPORT_URL` | Optional review list and reporting service. Both default to off. Local validation still checks files before installation. |
| `ONI_FLEET_PORT`, `ONI_FLEET_TOKEN_FILE` | A compatible local management service and its private credential file, for the separate fleet client only. |
| `ONI_RCON_FLEET_SNAPSHOT` | Optional health data source for the fleet client. |

Only use helpers and review services you trust. A configured reporting service can receive
the rejected item's listing, version, file name and reason. Keep executables outside
user-writable upload directories. Run the console with the minimum permissions it needs.

The console can use a local adapter for managed operations. The adapter, DJ service,
signed updater and deployment configuration are supplied by the operator. Changing a
setting alone does not install those components.

## Source and attribution

See [releases](https://github.com/ibigsnet/oni-rcon/releases) for public source snapshots.

Based on [viik2k/oni-rcon](https://github.com/viik2k/oni-rcon). This edition is licensed under
[GPL-3.0-or-later](LICENSE). See [NOTICE](NOTICE) for attribution.
