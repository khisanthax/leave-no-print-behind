# Operator guide

## Installation and service readiness

Use the [one-line install](../README.md) with an idle, owner-approved Linux instance. For an existing checkout run `python3 scripts/manage.py install` in the project directory. The installer looks for a single home directory ending in `_data` with regular `config/printer.cfg` and `config/moonraker.conf`, reads Klipper’s source path from the local API when ready, and defaults to `~/klipper` and `~/moonraker`. Pass `--data PATH`, `--klipper PATH` or `--moonraker PATH` for other layouts. Run as the account that owns the source checkouts. A symlink in each checkout loads this project’s code. Each printer needs a distinct data directory.

Existing `lnpb.cfg` and `lnpb.json` survive installation. Backups of edited service configs are in the instance’s `lnpb/backup-*` directory. The default worker environment uses pip in the project’s `.venv`. To use an existing compatible environment pass `--worker-python PATH`. Managed dependency updates require the dedicated environment. Use `--no-updater` for detached checkouts.

On a running instance the installer restarts Moonraker, waits for its replacement listener, checks the queue and requests the reported Klipper service restart. If the provider lacks that service it uses Klipper’s configuration restart. On upgrades that retain old Python modules, a full service restart may still be needed. The installer verifies readiness, component loading, matching gate version, active queue configuration and managed updater registration where enabled. Keep the queue paused throughout.

Configuration edits, managed links and changes to the dedicated worker environment remain reversible through activation. On failure the installer restores those resources, retries recovery and compares the previous service state. A failed recovery explicitly reports incomplete rollback and identifies the failure. Retain the configuration backups and any reported worker backup. If the API listener is down, recovery can request a restart of the previously reported active systemd Moonraker instance without asking for a password. Inspect service permissions, disk space and logs if recovery fails. The transaction cannot undo an external source checkout change, host failure or persistent filesystem fault.

Offline installation or `--no-restart` stages files only. Start the services when ready and run `python3 scripts/manage.py doctor` for verification and setup links. This is a staged operation without an activation result. Keep backups for manual recovery if a later, separately initiated startup fails.

## Cameras and framing

Open `/server/lnpb/setup` through the same Mainsail reverse proxy that serves the printer API, from an authorized browser. The printed .local address is a convenience for hosts with local name resolution. A separate UI host or a proxy requiring custom authorization headers can prevent direct access. Keep Moonraker authentication in place. The page uses raw browser-accessible snapshots for outlining. Only fresh worker captures can become references or admit a print. If no camera is available, enable its snapshot in Mainsail and reload. Use **Camera timing** only for a verified alternative clock. Failed acquisition leaves the previous calibration in place.

Moonraker supplies camera names, IDs, enabled state and snapshot URLs. A relative URL uses `webcam_origin`, normally the local Mainsail reverse proxy at `http://127.0.0.1`. Use a reachable local address if the UI is hosted elsewhere. Direct HTTP(S) snapshot URLs are supported. Configure a local credential-free snapshot route for the worker. The worker requests JPEG or PNG, caps each response at 8 MiB and rejects images over 10 megapixels. Moonraker discovery uses the Unix socket without an API token. [Moonraker webcam API](https://moonraker.readthedocs.io/en/latest/external_api/webcams/), [local API transport](https://moonraker.readthedocs.io/en/latest/external_api/introduction/#unix-socket-connection).

For advanced manual setup or a browser that cannot open the sheet, use `LNPB_CAMERAS` and edit `lnpb.json` from Mainsail’s config files. Set each camera's `corners` in perimeter order, starting at the upper left and continuing clockwise. Divide the raw pixel X by width minus one and Y by height minus one. Place the corners outside the entire printable surface while retaining useful texture. Run `LNPB_PREVIEW` and open `lnpb-preview.jpg` there. The annotated preview works independently of capture timestamps or homing. Its purpose is setup. Check for a blind strip behind the parked toolhead, plate clips, an oblique far edge and an excluded purge area. Use a higher camera angle if the far surface is hidden. Full coverage in every required view is a commissioning assumption.

| Clock value in lnpb.json | Expected source |
| --- | --- |
| `ustreamer` (default) | Online flag, monotonic grab and send timestamps, and wall-clock response timestamp from uStreamer. Remote cameras need synchronized wall time. |
| `unix` | A source verified to put the actual frame capture time in `X-Timestamp` as Unix seconds. |
| `host_monotonic` | A same-host source verified to provide the frame's timestamp in seconds from the host monotonic clock. |

Verify the camera implementation and challenge it by interrupting the input during the pilot. HTTP Date, a changing filename, a changing overlay or the arrival of an HTTP response cannot establish sensor freshness. A snapshot-only camera without usable timing can still provide a preview. Its job remains held for manual inspection. Clean clocks and two differing decoded images reduce stale-frame risk. A source that fabricates fresh-looking frames or obscures changes requires manual operation.

With the empty machine safely parked, the console equivalents are `LNPB_SAVE_PARK CONFIRM=PARKED` and then `LNPB_CALIBRATE CONFIRM=EMPTY`. Wait for the reference confirmation. Treat local settings, snapshots, profiles and backups as private.

## Plate and parking profiles

Add a named profile to `lnpb.json`, using the example in `config/lnpb.json`. Between jobs run `LNPB_PROFILE NAME=textured`. The selection, saved machine XYZ and calibration persist across restarts. Physically check the empty plate, verify the overlay, and save the park and reference for that profile. Each save of the park invalidates its old reference. A changed camera ID, resolved URL, resolution, crop, orientation or park requires recalibration. Abrupt changes of appearance also cause holds. Visually indistinguishable plate swaps require operator identification.

For a bed slinger, ensure the existing end routine leaves the bed's motion axis at the same machine coordinate as calibration. For a moving-Z bed, this includes Z. If a routine disables motors or the operator moves an axis by hand, treat the position as unknown. A moving bed can carry the previous part into the toolhead during an attempted park. Inspect by hand before operating the printer's ordinary controls to re-establish position. LNPB only records and compares a pose.

The gate accepts a default axis tolerance of 0.5 mm, configurable from above zero through 2 mm. Measure the real repeatability and check the camera view before changing the tolerance. The operator owns the inspection pose and any changes to existing park routines.

```ini
[leave_no_print_behind]
automatic_profiles:
capture_completed: False
pose_tolerance: 0.5
# Optional instance-specific overrides
# profiles: ~/printer_data/config/lnpb.json
# data_dir: ~/printer_data/lnpb
# moonraker_socket: ~/printer_data/comms/moonraker.sock
# webcam_origin: http://127.0.0.1
```

Profiles may require one to four cameras. The worker captures up to two camera pairs at a time. All configured views must qualify. Very low frame rates, low texture, glare, moving shadows, strong white-balance changes or long effective capture times can produce a hold on an empty plate.

Guided capture starts in observe mode, including on a previously commissioned plate. The sheet’s **Supervised qualification** section records the owner’s decision for that capture only and lets the operator return to observe mode. A guided profile uses that recorded decision in preference to `automatic_profiles`. Before any camera or park changes, return the profile to observe mode. A guided save backs up the preceding profile file in `lnpb/previous-profiles.json`.

For legacy console-only profiles, leave `automatic_profiles` empty for observe mode. After piloting each physical plate and camera configuration, list only the commissioned profile names, separated by commas. Remove a profile from that list before changing its mounting, optics, park or calibration.

## End-of-print integration

Set `capture_completed: True` to request a passive full-frame photo after a successful native completion. The guard allows a short settling period and skips the photo if it cannot verify the park. An arriving print takes priority over the photo. For a custom existing end routine, `LNPB_COMPLETED` can be called once the known park is settled. If axes lose homing immediately after the request the photo is discarded. The most recent completed image per profile is stored at `~/printer_data/lnpb/completed-<profile>.jpg`. Completed photos never update the empty-bed reference.

## Queues, updates and rollback

Keep `[include lnpb-queue.conf]` last in `moonraker.conf`. It blanks Moonraker's effective queue transition. Move any desired preparation inside the file's start macro. If installation reports an existing queue preamble, review it before removing it or invoking the installer with `--disable-queue-preamble`. Both online and offline installers inspect main and fallback configuration, including included files. An existing nonempty preamble needs explicit consent. The supplied doctor checks both the last include and the running value. After configuration changes, restart the affected services while idle and rerun doctor. A queue-only pause stops future queue items. To drop a request already transferred to LNPB, cancel the held job.

For managed updates, use a standalone Git checkout tracking a maintained origin and branch. An offline transport bundle is a snapshot. To receive new versions, point the checkout at the operator's maintained Git mirror first and verify the branch tracks its remote. The standard install activates Update Manager automatically. To add it separately after an opt-out, run the following command.

```sh
python3 scripts/manage.py update-manager
```

After installation and readiness verification, refresh Update Manager in Mainsail and verify the reported origin and revision. Apply updates between jobs. Restart both services after updating, rerun doctor, and rerun the pilot smoke checks. A mismatched running gate and worker hold jobs. The updater maintains the dedicated `.venv` dependencies and leaves restarts under operator control. [Moonraker Update Manager configuration](https://moonraker.readthedocs.io/en/latest/configuration/#git-repo-configuration)

Use Moonraker's per-extension rollback after a managed update. For an offline recovery, retain the original bundle or checkout. Check out the known-good tag while idle, reinstall the matching `requirements.txt` into the dedicated environment and restart Klipper. Return to the tracking branch before resuming managed updates. Restore saved configuration from the timestamped backup if the problem concerns config changes. Review unrelated edits made after the backup before restoring it.

## Troubleshooting

| Observation | Recovery |
| --- | --- |
| Paused at zero bytes | Read the LNPB prompt or run `LNPB_STATUS`. Remove the obstruction after physical inspection, then recheck the same job. |
| Position unverified, moving or outside park | Inspect the physical bed first. Restore the known pose using the existing safe procedure or physically confirm a one-job override. |
| Missing, stale or frozen camera | Check Mainsail camera registration, local snapshot route, capture clock and camera input. A preview can help identify the selected camera. Restore it and recheck. |
| Lighting, texture or alignment hold | Restore diffuse lighting, clean the lens and check the camera mount and selected plate. Physically verify the full surface before taking a replacement reference. |
| Worker stopped or version mismatch | Verify the configured interpreter can import Pillow and NumPy. Restore the matching checkout and environment. Restart Klipper while idle. The held request can be recovered. |
| File or calibration changed | Cancel the held request, verify the file and profile, then submit a new request. A file modified in place or replaced on disk loses its previous admission identity. |
| Klipper restarted with a held file | Look up its new job ID. Verify position and plate, then recheck. Old buttons and confirmation codes expire. |
| Interrupted start | Inspect how far the physical printer actually progressed. Cancel the ambiguous record and explicitly resubmit the correct file when safe. |
| Previous native print errored | Review the Klipper error. After making the printer safe, clear the old loaded file with `SDCARD_RESET_FILE` and submit a fresh request. |
| Prompt dismissed or another UI is connected | Use native Resume for a fresh inspection or `LNPB_STATUS` to reopen the warning. Console equivalents are `LNPB_RECHECK`, `LNPB_CANCEL`, and `LNPB_OVERRIDE JOB=<current-id>` followed by the displayed, short-lived `LNPB_CONFIRM` command. |
| Startup refuses a reserved SD command or data directory | Remove conflicting start/select/seek aliases, or give each printer its own LNPB data directory. Existing end macros and normal pause/resume macros are supported. |
| Damaged pending journal | Keep the queue paused and the printer idle. Inspect the machine and the saved filename. Archive the damaged `pending.json` outside the data directory after reconciliation, restart Klipper and submit the desired file afresh. |

## Uninstall

Finish or cancel jobs, pause the queue, and run `python3 scripts/manage.py uninstall` with the same instance paths used at installation. Online removal restarts and verifies the prior service configuration without the guard and updater. For staged removal, restart Moonraker and Klipper manually and verify that the guard and managed updater have disappeared. Normal file starts are then unguarded. Earlier queue-transition configuration becomes effective again.

The default uninstall detaches this instance. It retains backups, reference images, profiles, the worker environment and both shared links. Pass `--remove-extra` on the last instance to remove both links as well. After verifying recovery, the operator may archive or delete the retained project, configuration examples and instance data. For an interrupted installation, inspect the timestamped `backup-*` directory under the instance's `lnpb` directory and rerun the idempotent installer or uninstaller.
