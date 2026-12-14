# Temporary camera research recorder

This opt-in research utility runs on the owner's Windows workstation for a finite interval. It never installs a service, touches PrinterNVR files, sends printer commands or changes admission. The only remote operations are read-only named snapshots, status, history, metadata and job file downloads through the registered RC5 fleet client. Keep the entire data directory private, including exports and reports.

## Local use

Copy bridge.py, recorder.py, check.py and Control.ps1 into a new private folder outside Git. Use Python 3.13 with local NumPy and Pillow. The client reads the existing Codex RC5 registration. Run `python -B check.py` in that folder before enabling automatic curation. Tests create a disposable archive and use no live printers. Use only previously approved targets. The deployment here was prepared locally with a private settings.json.

| Setting | Meaning |
| --- | --- |
| printers | Object keyed by approved fleet printer identifiers. Each value maps unique camera aliases to exact registered camera names. Never include passwords or URLs. |
| until | Absolute Unix timestamp in seconds. Start refuses expired sessions. |
| budgetGB, reserveGB | Decimal storage ceiling and free-space floor, initially 100 and 12. Allow extra headroom for database growth and concurrent transfers. |
| burst | Seconds between transition requests, initially three. Normal requests are every ten seconds including idle. |
| cleanup | JSON boolean, initially false. Enable only after the deletion tests pass. The nightly worker rereads this flag. Other settings take effect on the next start. |

Use PowerShell in the private folder. Start and stop operate only on this process. Stop signals the loop and allows pending reads to drain. Wait until status.json records stopped before restarting. The process ends at the configured deadline. No automatic restart after logout, reboot or sleep. A stale status time means a gap even if the last PID looks valid.

- `./Control.ps1 start` launches one hidden collector with an exclusive instance lock.
- `./Control.ps1 status` shows the rolling five-minute camera snapshot, receipt times, budget flag and usage.
- `./Control.ps1 report` writes preview.json without deleting anything.
- `./Control.ps1 export` creates a new private sibling ZIP. Optional `-Destination` takes an absolute new ZIP filename outside the recorder. Allow space for a second copy. It exports the full archive so the job intervals can be reviewed with context. It uses a database snapshot, holds off pruning, and verifies image and G-code digests. Discard a failed partial ZIP. An interrupted export can leave export.lock, disabling deletion until verified and cleared.
- `./Control.ps1 stop` ends collection without clearing the archive.

## Evidence and curation

The workstation samples status about every two seconds and requests a one-minute faster burst on startup and observed state or filename changes. Each camera has at most one outstanding read. Record missed busy slots, failures, request and receipt timestamps, source identity and dimensions. Keep original JPEG bytes. Separate workstation time from device event time. No sensor timestamps, maximum frame age, native sensor limits or exact physical positions are inferred. The ledger stores toolhead and G-code position snapshots alongside print state. Earlier and later events can be joined by printer and UTC. The state at request is only context.

Poll the latest ten history rows at transitions and periodically. Require filename and plausible history state for immediate job tags. Retain timestamps and IDs to resolve ambiguity on replay. G-code is deduplicated by SHA-256 and checked against download digest, size and unchanged pre-job modification metadata. Overwritten, unavailable or oversized sources can be missing. Job history cannot authenticate the executed bytes. Keep repeated filenames and designs separate. Long downtime, very short jobs and gaps can defeat reconstruction.

The first run writes a baseline report. At the next local date change the worker processes eligible frames older than 20 minutes and saves a dated report under reports. It measures current bytes, discarded image bytes, frame count, missing observations, sequence windows and recent events. Disk allocation can differ because SQLite reuses pages. The budget includes the working archive, excluding separate exported copies. Pause new image writes with headroom near capacity. Never evict protected jobs to make room.

Protect active and paused evidence, uncertain states, state transitions, ten minutes of pre/post context, and changes in position or visual appearance. Compare RGB thumbnails to the previous frame and a retained anchor, checking global and local differences. Keep changes and adjacent context. Steady idle periods retain approximately five-minute samples and interval endpoints. Noise, glare or motion can leave more. A scene change after completion is only a removal candidate. A reported complete window is a timing and evidence checklist, never proof that removal happened, that a plate is empty or that photos are fresh.

Reject undecodable responses before saving. The nightly pass can remove a damaged redundant idle copy only inside an eligible group. Require a generated identifier, ownership ledger, matching file identity, single link, retained neighbors and unchanged protection before unlinking. Unexpected valid replacement content stays. The intent is flushed to deletions.jsonl before removal and a deletion record follows success. All frame metadata and hashes remain. Never point this folder at a recording library.

## Validation

The initial six-view screen returned four 1920 × 1080 sources, one 1280 × 720 and one 640 × 480. A steady sample averaged about 642 kB per set or 5.5 GB/day at ten seconds, before bursts and metadata. Actual consumption varies with content. A tested startup export contained 347 original JPEGs with distinct verified hashes and three G-code files. This is a partial-window export. No complete physical removal cycle was demonstrated during setup. See the project log for verification scope.

## Optional external archive

Keep the application, controls, status, settings and process lock on the workstation. An existing private archive can be selected with the absolute directory in archive, its unique .archive-id marker value in archive_id and its filesystem allocation size in bytes in allocation_unit. The directory must already have a consistent ledger.sqlite. Never configure an empty disk as a replacement for missing evidence. Use a stopped recorder and a consistent database backup when migrating. Verify content hashes and update file identities only for previously owned, verified copies. Preserve the old archive until verification.

Images, source files, reports, deletion manifest and ledger follow the selected archive. Default exports are siblings of that directory. Budget estimates round files up to allocation units and exclude separate ZIP copies. Keep the drive connected throughout recording. A missing or mismatched volume prevents normal operation. Check status and restart manually after reconnecting if needed. No automatic fallback or persistent service.
