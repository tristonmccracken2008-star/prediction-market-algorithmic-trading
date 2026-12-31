# Deployment templates

These files are **illustrative templates**. They show the pattern used in the private deployment, not its actual configuration. Names, paths and limits are placeholders.

| File | Purpose |
|---|---|
| `collector.service.example` | Market-data process: no credentials, restarts by itself, limited memory |
| `executor.service.example` | Order process: verifies the release first, holds the only credential, does not restart by itself |
| `backup.timer.example`, `backup.service.example` | Hourly encrypted backup |

The main choice is the restart policy. A collector can always restart safely. An executor that stopped unexpectedly may have an order in doubt, so its restart needs either a person or a narrow, tested rule.

See [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md) for the reasoning.
