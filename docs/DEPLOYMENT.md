# Testing and deployment

The first live version ran on a laptop, where sleep and closed lids caused much of the downtime. In mid-November it moved to a small AWS instance in a US region.

## Release process

1. Develop in a separate worktree. Production files are never edited in place.
2. Run the tests. The largest branch of the private system contains more than 4,000 test functions.
3. Request a separate review for changes to the order path. Reviews were mostly done by a second AI agent that had not written the change.
4. Build a bundle with a checksum for every file.
5. Rehearse the installation and the rollback.
6. The owner approves and starts the release.
7. Watch the first orders, and keep the previous version ready.

## Production setup

| Area | Approach |
|---|---|
| Processes | Separate system services and users for collection and trading |
| Credentials | Provided by the service manager to one process; never in code, logs or environment variables |
| Start checks | File checksums, clock accuracy, reconciliation and owner approval |
| Restart | Collectors restart by themselves. The trading process did not at first; later, a narrow rule allowed it after specific, understood stops |
| Backup | Hourly, encrypted, stored outside the server. The server can add backups but cannot delete them. Restore was tested |
| Monitoring | Health checks, alerts, read-only status views |
| Storage | Old data removed in small steps, away from active trading times |

[`deploy/`](../deploy) contains generic templates. They are not the real configuration.

## Lessons

- **Memory pressure looks like a slow network.** One missed order was caused by a small instance swapping to disk.
- **Maintenance competes with trading.** Cleanup and backup jobs needed limits and a schedule.
- **Too many alerts are as bad as none.** Most early alerts were noise and hid the important ones.
- **Tests need cleaning up too.** Test processes left running for hours were a likely cause of one collector slowdown, which led to strict rules on time limits and cleanup.
