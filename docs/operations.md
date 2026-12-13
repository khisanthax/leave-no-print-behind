# Operator guide

## Installation and service readiness

Use the [one-line install](../README.md) with an idle, owner-approved Linux instance. For an existing checkout run `python3 scripts/manage.py install` in the project directory. The installer looks for a single home directory ending in `_data` with regular `config/printer.cfg` and `config/moonraker.conf`, reads Klipper’s source path from the local API when ready, and defaults to `~/klipper` and `~/moonraker`. Pass `--data PATH`, `--klipper PATH` or `--moonraker PATH` for other layouts. Run as the account that owns the source checkouts. A symlink in each checkout loads this project’s code. Each printer needs a distinct data directory.

Existing `lnpb.cfg` and `lnpb.json` survive installation. Backups of edited service configs are in the instance’s `lnpb/backup-*` directory. The default worker environment uses pip in the project’s `.venv`. To use an existing compatible environment pass `--worker-python PATH`. Managed dependency updates require the dedicated environment. Use `--no-updater` for detached checkouts.

On a running instance the installer restarts Moonraker, waits for its replacement listener, checks the queue and requests the reported Klipper service restart. If the provider lacks that service it uses Klipper’s configuration restart. On upgrades that retain old Python modules, a full service restart may still be needed. The installer verifies readiness, component loading, matching gate version, active queue configuration and managed updater registration where enabled. Keep the queue paused throughout.

Configuration edits, managed links and changes to the dedicated worker environment remain reversible through activation. On failure the installer restores those resources, retries recovery and compares the previous service state. A failed recovery explicitly reports incomplete rollback and identifies the failure. Retain the configuration backups and any reported worker backup. If the API listener is down, recovery can request a restart of the previously reported active systemd Moonraker instance without asking for a password. Inspect service permissions, disk space and logs if recovery fails. The transaction cannot undo an external source checkout change, host failure or persistent filesystem fault.

Offline installation or `--no-restart` stages files only. Start the services when ready and run `python3 scripts/manage.py doctor` for verification and setup links. This is a staged operation without an activation result. Keep backups for manual recovery if a later, separately initiated startup fails.

## Cameras and framing

Open `/server/lnpb/setup` through the same Mainsail reverse proxy that serves the printer API, from an authorized browser. The installer’s Setup link uses the normal Mainsail host. The direct Moonraker fallback assumes Mainsail runs at the root of the same host on the default web port. For custom proxies use the setup path at your actual Mainsail origin. The printed .local address is a convenience for hosts with local name resolution. A separate UI host or a proxy requiring custom authorization headers can prevent direct access. Keep Moonraker authentication in place. The page uses raw browser-accessible snapshots for outlining. Only fresh worker captures can become references or admit a print. If no camera is available, enable its snapshot in Mainsail and reload. Use **Camera timing** only for a verified alternative clock. Failed acquisition leaves the previous calibration in place.

Moonraker supplies camera names, IDs, enabled state and snapshot URLs. A relative URL uses `webcam_origin`, normally the local Mainsail reverse proxy at `http://127.0.0.1`. Use a reachable local address if the UI is hosted elsewhere. Direct HTTP(S) snapshot URLs are supported. Configure a local credential-free snapshot route for the worker. The worker requests JPEG or PNG, caps each response at 8 MiB per image (one buffered part may be discarded) and rejects images over 10 megapixels. Moonraker discovery uses the Unix socket without an API token. [Moonraker webcam API](https://moonraker.readthedocs.io/en/latest/external_api/webcams/), [local API transport](https://moonraker.readthedocs.io/en/latest/external_api/introduction/#unix-socket-connection).

For advanced manual setup or a browser that cannot open the sheet, use `LNPB_CAMERAS` and edit `lnpb.json` from Mainsail’s config files. Set each camera's `corners` in physical order from rear left through rear right, front right and front left, even for a mirrored image. Divide the raw pixel X by width minus one and Y by height minus one. Include the selected bed region. Smooth surfaces can use the surrounding fixed structure. Run `LNPB_PREVIEW` and open `lnpb-preview.jpg` there. The annotated preview works independently of capture timestamps or homing. Its purpose is setup. Check for a blind strip behind the parked toolhead, plate clips, an oblique far edge and an excluded purge area. Use a higher camera angle if the far surface is hidden. Check the full printable area across the combined views.

| Clock value in lnpb.json | Expected source |
| --- | --- |
| `auto` (default) or `ustreamer` | Online flag, monotonic grab and send timestamps, and wall-clock response timestamp from uStreamer. Remote cameras need synchronized wall time. |
| `unix` | A source verified to put the actual frame capture time in `X-Timestamp` as Unix seconds. |
| `host_monotonic` | A same-host source verified to provide the frame's timestamp in seconds from the host monotonic clock. |

Leave **Camera timing** on Automatic. A [retained startup JPEG](acquisition.md) can predate a new connection even when the sensor is running. The worker recognizes both older and current uStreamer snapshots. With no timing headers it also tries a matching registered MJPEG stream on the same endpoint when available. The worker discards the first part and can [drain a short backlog](freshness.md) using each candidate’s own timing. A moving preview cannot by itself establish when an image was captured. A registered go2rtc viewer ending in `stream.html` or `webrtc.html` with one named source can supply a preview even without a separate snapshot URL. The configured still takes priority. Use only [existing fixed views](fixed-views.md). If timing or combined coverage is unverified, remain in observe mode. Changing the clock selector cannot supply missing information.

Verify the camera implementation and challenge it by interrupting the input during the pilot. HTTP Date, a changing filename, a changing overlay or the arrival of an HTTP response cannot establish sensor freshness. A snapshot-only camera without usable timing can still provide a preview. Its job remains held for manual inspection. Clean clocks and two differing decoded images reduce stale-frame risk. A source that fabricates fresh-looking frames or obscures changes requires manual operation.

With the empty machine safely parked, the console equivalents are `LNPB_SAVE_PARK CONFIRM=PARKED` and then `LNPB_CALIBRATE CONFIRM=EMPTY`. Wait for the reference confirmation. Treat local settings, snapshots, profiles and backups as private.

## Visual arrangements and qualification

To support multiple physical plates, use `config/lnpb.json` as an example and select a profile between jobs with `LNPB_PROFILE NAME=textured`. The active selection persists across restarts. A visually identical plate swap requires operator identification.

Each raw camera view contains a quadrilateral in physical order. By default it spans the whole usable plate. For partial coverage, select opposite cells of the visible rectangle before outlining it. Optionally mark cells covered even partly by an expected head or other structure. The map is a coarse 8 × 8 planning aid. The top row is the rear of the plate. For advanced configuration `area` is the rectangle’s left, top, right and bottom grid boundaries from 0 to 8 and `hidden` lists zero-based row-major cell numbers. Declared gaps keep the setup in observe mode. Even complete declared coverage needs physical verification of the view near cell boundaries, edges and behind the nozzle.

The orange plate outline always participates in inspection. The dashed outline shows the suggested surrounding area for the toolhead, gantry and alignment features. Check especially high parks, side views and tilted cameras. If necessary open **Adjust inspection region**. Tap an edge to insert a point, drag a point to move it or select it and use **Remove point**. **Use automatic region** discards the adjustment. Keep vertices in order around the structure. The optional manual field `roi` is a simple polygon of normalized image points. An adjustment cannot exclude any part of the marked plate. Motion inside this region can still cause a hold.

For another normal end position use **Add another resting position**. Check the outlines and shaded cells against the new photos. Choose the most similar saved layout, then select the camera picture to change only what differs. For a moving bed check its projection at each intended Y or Z. Mark occlusions separately for each position. An orange gap must be covered by a second camera at the **same** position. Use **Update a saved position** to correct an individual map and recapture the corresponding empty scene. Use **Recalibrate** when the camera set or timing changes or you want to replace the entire set. It preselects previous settings for review. No position change requires LNPB to move a motor or change the existing end routine or idle timer.

Both guided and console captures use the same authority record. `LNPB_SAVE_PARK` stages a stationary arrangement. Only successful capture replaces the active reference and revokes the previous decision. A guided save retains `lnpb/previous-profiles.json`. The current reference contains full-scene images. Store it locally with the other private printer data. Owner approval applies only to this calibration with its matching contents, file identity and camera configuration. A restored reference, older calibration, camera identity or URL change, crop change, resolution change or mismatched metadata needs review. Repeat setup and supervised trials when the previous decision no longer applies.

For console-only recovery, `LNPB_STATUS` reports the current capture revision. Use the setup sheet for promotion or, after the owner approves the physical trials, run `LNPB_QUALIFY REVISION=<capture> CONFIRM=PILOT_APPROVED`. Use `CONFIRM=OBSERVE` to return to physical checks. Use `LNPB_CALIBRATE CONFIRM=EMPTY ADD=1 REVISION=<capture>` only when you have verified that the first map still applies to the new view. Replace `ADD=1` with `POSITION=2` to recapture the second position with its existing verified map. Use the visual sheet when the outlines or visibility differ. Any change creates an unapproved calibration. Legacy options `automatic_profiles` and `pose_tolerance` have no effect on clearance.

## Upgrading saved views

Updating from `0.1.0-camera.dev` keeps the saved comparison method in each position. A new or deliberately recaptured empty view can use local lighting compensation. Use **Recalibrate** only with a verified empty bed. Recapture retires the prior approval and requires supervised qualification before automatic use. No extra lighting samples or timestamp settings are required.

The sampling development build keeps each saved view's comparison method. Lighting fixes for reflections and thin color changes can affect existing comparisons. Only new eligible empty captures include an additional averaged plate image in the reference. Where present, the reference uses format 5. No extra setup step is needed. Earlier workers cannot read format 5.

Before rolling back to an older build, keep the matching previous calibration and profile together. A saved position using the new method makes the archive unreadable to the older worker, which will hold inspection. Restore the matching backup or capture and qualify the views with that version. Never copy approval between calibrations.

A full-frame pilot from the previous development build cannot qualify a newly derived region. A single full-scene reference opens in observe mode with its existing outline. Verify the new region during the supervised pilot before promotion. A prior crop can contain light from outside the plate near a bright rail. If an unchanged edge now causes a hold, use **Recalibrate** with the saved outline to refresh the pixels. An earlier shared map for several positions can only suggest an outline. Recreate each resting view using its actual coverage. Older bed-only references lack the required scene and need fresh capture. A profile name cannot confer approval.

```ini
[leave_no_print_behind]
capture_completed: False
# Optional instance-specific overrides
# profiles: ~/printer_data/config/lnpb.json
# data_dir: ~/printer_data/lnpb
# moonraker_socket: ~/printer_data/comms/moonraker.sock
# webcam_origin: http://127.0.0.1
```

Profiles may require one to four cameras. The worker captures up to two camera pairs concurrently. A brief transport fault or disturbance can trigger one complete fresh acquisition. A stable mismatch, invalid timestamp or failed final attempt retains the request. A transition into idle during an otherwise successful check can require a fresh inspection. No camera is polled in the background between jobs.

## End-of-print integration

Set `capture_completed: True` to request a passive full-scene thumbnail for each camera after a successful native completion. The guard allows a short settling period and skips the photo if the printer does not settle. An arriving print takes priority over the photo. For a custom existing end routine, `LNPB_COMPLETED` can be called once the known park is settled. If the motion clock changes during capture the photo is discarded. The most recent completed image per profile is stored at `~/printer_data/lnpb/completed-<profile>.jpg`. The file is a vertical JPEG sheet of second-frame thumbnails, each at most 720 × 480. A skipped or failed capture can leave an older sheet in place. The photo never updates the empty-bed reference or decides a start. See the [offline comparison](completion-study.md).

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
| Moving or unfamiliar view | Inspect the physical bed first. Compare the view with the approved arrangement. Recheck after correcting the view or physically confirm a one-job override. |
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
