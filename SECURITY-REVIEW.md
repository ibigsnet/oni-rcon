# Operator safety

Use the standalone client for direct RCON connections. Bind the game console to
loopback and use the SSH option when connecting from another machine.

- Keep credentials and server inventories in private configuration outside this repository.
- Install trusted helpers with fixed absolute paths. Run them with only the access they require.
- Keep automation settings and notification history accessible only to their operators.
- Verify the destination before enabling an optional reporting service.
- Use the demo and synthetic examples when sharing screenshots or bug reports.

Report security concerns privately to the maintainer. Include the version, the affected
feature and how to reproduce the issue with fictitious data. Omit passwords, webhook URLs,
real server names and player data.

Based on [viik2k/oni-rcon](https://github.com/viik2k/oni-rcon). This edition is licensed under
[GPL-3.0-or-later](LICENSE). See [NOTICE](NOTICE) for attribution.
