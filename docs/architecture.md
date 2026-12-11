# Architecture and scope

LNPB admits local G-code files on a single Klipper virtual SD instance. Klipper owns the held request and the only release operation. A short-lived Python process reads Moonraker's existing camera registry over its local Unix socket and analyzes snapshots. Mainsail displays native printer status and action prompts. There is no additional listener, account, service or dashboard.

## Upstream contract

| Entry point | Behavior used by LNPB |
| --- | --- |
| Mainsail start/reprint and Moonraker HTTP or JSON-RPC print start | Moonraker issues `SDCARD_PRINT_FILE`. |
| Moonraker file upload with print set and OctoPrint-compatible slicers | The upload handler or select-and-print handler calls the same print API. |
| Job queue, including automatic transitions | A successful start request removes exactly one queue entry. Klipper accepts ownership of the paused request, journals it locally, and reports native paused status. An occupied guard rejects a competing request. |
| Traditional SD commands | LNPB retains the `M23` selection and gates `M24`. A paused, already admitted file can resume. External seeks require a fresh job submission. |
| Mainsail Resume, Pause, Cancel and Klipper's pause_resume webhooks | The webhooks dispatch the named G-code commands. During a hold these commands operate on the pending request before any existing user parking or restore macro executes. |
| Update Manager | The local checkout, Git origin, branch, worker environment and requirements use Moonraker's git_repo format. |

Sources at the reviewed revisions include [Mainsail start](https://github.com/mainsail-crew/mainsail/blob/2040cb3791cb84c3a011b41d018b0fcf2f40d147/src/components/dialogs/StartPrintDialog.vue), [Mainsail prompts](https://github.com/mainsail-crew/mainsail/blob/2040cb3791cb84c3a011b41d018b0fcf2f40d147/src/components/dialogs/TheMacroPrompt.vue), [Moonraker start](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/components/klippy_apis.py), [file uploads](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/components/file_manager/file_manager.py), [slicer compatibility](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/components/octoprint_compat.py), and [job queue](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/components/job_queue.py).

Klipper has no public veto between opening a virtual SD file and scheduling its reader. LNPB takes over the normal start/select commands through the G-code registry. On release it uses the native virtual SD selection helpers, verifies the actual file descriptor and calls the native resume method under the G-code mutex. These private interfaces make upstream revision testing necessary. A macro that aliases or replaces a reserved SD start/select/seek command causes startup to fail. A required extra missing from the explicit printer configuration also prevents printer readiness. All upstream source files remain upstream-owned. [Virtual SD reader](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/extras/virtual_sdcard.py), [G-code registry](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/gcode.py), [pause/resume webhooks](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/extras/pause_resume.py).

## Admission and recovery

1. Resolve the regular file under the configured virtual SD root. Record its device, inode, size, modification time and change time. Journal the held request before acknowledging it. Each hold receives a new opaque job ID.
2. Report a native paused job without opening an SD reader. Capture starts only with homed XYZ, the saved machine coordinates, an empty lookahead and at least 350 ms of settling. The complete machine XYZ includes a Cartesian moving bed's Y position.
3. Capture two time-qualified frames per required view. Each view uses a calibrated quadrilateral, a 256 by 256 inspection grid and a camera identity. Both views of time and every selected camera must pass. Timeout, crash, saturation, insufficient texture, implausible light changes, local residuals or loss of registration all retain the job.
4. At commit, verify that the worker belongs to this request, the machine is ready, pose and motion history match, the configuration and reference are current, the job file matches and the decision is still fresh. The camera process has no command-submission function. A manual release requires a matching job ID, a short-lived second confirmation and a fresh queue configuration check.
5. Persist an ambiguous-start marker before scheduling the native reader. Release authority is consumed by that one dispatch. A restart recovers a held filename with a new ID. An interrupted dispatch requires operator reconciliation and resubmission. The guard never retries a possibly started print automatically.

## Commissioning boundaries

The final Moonraker include supplies an empty effective queue transition. Moonraker merges included configuration in order and can execute a configured transition before the print API. Keep the include last and verify the effective value with the supplied doctor after configuration changes. Put preparatory G-code inside the admitted print. [Moonraker configuration parser](https://github.com/Arksine/moonraker/blob/73e8d797660c157ba5740820bef4238c5537e731/moonraker/confighelper.py).

Raw host-streamed G-code, commands issued separately before a print request, manual console moves, third-party code accessing Klipper internals, hardware buttons wired to actuators, and independent automation reacting to a paused job operate outside virtual SD admission. Use supported file-upload/print modes and review automation on each pilot. Reported homing and coordinates cannot independently establish physical position after skipped steps or a manually shifted bed. Each camera must see the full collision-relevant plate from the saved pose. Calibration and deliberate overrides rely on a person inspecting the physical plate.

If registered, the conventional `PRINT_START` and `START_PRINT` macros require dispatch from the admitted SD reader. A duplicate cancel or resume from a previously canceled held job is inert. Manual heater and motion commands remain normal machine controls.

uStreamer supplies capture, send and online fields. Its generic X-Timestamp is the snapshot response time. LNPB uses capture age and two different decoded bed images. Optional camera clock modes require the operator to verify the origin of the capture timestamp. The same-host monotonic mode requires the same boot clock. [uStreamer snapshot implementation](https://github.com/pikvm/ustreamer/blob/master/src/ustreamer/http/server.c), [MJPG-streamer HTTP implementation](https://github.com/jacksonliam/mjpg-streamer/blob/master/mjpg-streamer-experimental/plugins/output_http/httpd.c), [Moonraker webcam registry](https://moonraker.readthedocs.io/en/latest/external_api/webcams/).
