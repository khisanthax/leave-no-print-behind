# Release-candidate evidence

For the current development tree, see [inspection regions and per-position acceptance](regions.md). The [quiet-start review](refinement.md) and [original visual inspection record](acceptance.md) cover the intervening revisions. This historical record stays tied to the original candidate.

**Historical criterion.** The owner superseded the smallest-remnant qualification below on 2026-12-12. Use the [current completed-print criteria](regions.md#completed-print-acceptance) and [physical pilot](pilot.md) for new evaluations. The original results remain unchanged.

Candidate v0.1.0-rc.1 targets a supervised physical pilot. All results below come from controlled software tests on x86-64 Linux under WSL. The printer, actuators and camera scenes were simulated. Klippy, Moonraker, Mainsail and the Git updater ran upstream code.

## Acceptance record

| Requirement | Evidence |
| --- | --- |
| Admission before the first file command | The native stack held a named file at zero bytes with no open SD reader. The simulated heat, home, probe and move trace stayed empty. After a clear recheck, the exact original command sequence ran once. |
| Entry points and ownership | Mainsail's print API, native and OctoPrint-compatible upload-and-print, OctoPrint select-and-print, M23/M24 and FIFO automatic transitions reached the same guard. Concurrent requests produced one owner. The next queued file stayed distinct. |
| Native controls | A headless Chromium session selected the file and clicked Print in the released Mainsail v2.19.0 client. Mainsail rendered the filename and hold reason. Recheck, the override confirmation dialog, Keep held and Cancel acted on the simulated printer. Existing motion-producing resume/cancel macros were intercepted during a hold. A genuinely paused admitted job resumed through its original macro. |
| Deliberate, single-job authority | Old IDs, expired or withdrawn confirmations, file edits and a second submission of the same filename were rejected. A fresh operator confirmation released exactly the selected file. |
| Camera, position and profile failure handling | Tests covered disconnection, plausible timestamps on frozen imagery, stale capture time, an indefinitely trickling camera response, missing and replaced calibration, resolution changes, lost homing and motion away and back to the same XYZ during capture. Failed recalibration preserved the previous reference. |
| Process death and recovery | Killing the analysis process held the job. Killing Klippy recovered the held filename with a new ID and unknown coordinates. Killing it after dispatch produced an ambiguous-start hold that required cancellation and resubmission. Removing the configured extra prevented Klipper readiness. |
| Installation and lifecycle | The upstream harness ran the actual installer and doctor. Unit tests exercised repeated installation/removal, byte-preserving restoration of CRLF config with SAVE_CONFIG, fallback configuration, unrelated files and rollback after a mid-install write failure. Moonraker's real Update Manager discovered, fast-forwarded and rolled back a tagged local Git fixture. |
| Documentation and pilot | The operator guide covers camera clocks, plate profiles, saved parks, queue ordering, completion photos, updates, recovery and uninstall. The pilot protocol specifies a cold marker file, physical ground truth, stop criteria and per-profile promotion. |

The primary stack used Klipper `9ef7a5b018ce` and Moonraker `73e8d797660c`. The compatibility lane used Klipper v0.13.0 `61c0c8d2ef40` with Moonraker v0.9.3 `71f9e677b81a`. One-, two- and four-camera configurations completed calibration and inspection. The native Mainsail check used the v2.19.0 release bundle. Exact commands and environment details are in the [reproduction guide](testing.md).

The release checks included 12 passing unit tests, both native compatibility lanes, the camera fault and resource suite, the Mainsail browser workflow and an Update Manager update/rollback cycle. Python compilation and Ruff's import, syntax and undefined-name checks passed. The review found no outstanding release blocker for the supervised pilot within the documented file-admission scope.

## Detection results

The final matrix contains 864 synthetic two-frame decisions across three plate appearances, overhead and oblique views, and eight scene seeds. Each decision uses the same quality, temporal stability and comparison functions as the worker. The native stack separately exercises camera timestamps, JPEG decoding, profile binding and actual release. The fixtures model grain, projected geometry, camera noise, illumination and simple occluders. They provide an engineering regression set.

| Ground truth | Cases | Held | Cleared |
| --- | ---: | ---: | ---: |
| Empty, brighter, or dimmer with a broad shadow | 144 | 0 | 144 |
| Visible object, including previous print, flat, plate-colored, black, white, red, small and high-contrast speck | 384 | 384 | 0 |
| Unreliable or obstructed view, including toolhead, plate change, camera shift, poor light and glare | 240 | 240 | 0 |
| Faint one-grid-pixel remnant | 48 | 0 | 48 |
| Object with an optically identical appearance to the reference | 48 | 0 | 48 |

**Both last rows are missed hazards in automatic mode.** Their inclusion matters when deciding whether a specific printer can use automatic clearance. A human must qualify the smallest hazardous remnant at the weakest-covered part of that plate. The 256 by 256 normalized grid does not imply a physical millimeter limit. Source pixels, perspective, transparency, texture and occlusion determine what can be seen. Observe mode holds even a matching image. [Per-condition counts and timings](synthetic-results.json)

The eight seeds include six cases used in the small-object remediation cycle and two additional seeds. There is no independent real-camera corpus or physical false-clear rate. Replayed video with a dishonest source clock, shifted hardware that still appears homed, a wrong empty reference, or an area omitted from a camera's field of view can invalidate the decision.

## Review and remediation history

| Pass | Finding | Correction and verification |
| --- | --- | --- |
| 1. Research and implementation | File macros can run too late. Moonraker can execute queue preparation even earlier. | Gate at native SD admission. Put an empty native queue transition in a final include. The fixture deliberately configured a preheat upstream of that include. Automatic transitions produced zero preheat commands. |
| 2. Critical code and integration review | The Klipper macro registry also includes its factory. Klipper treats a member named `stats` as a callable statistics hook. Both initially prevented readiness on a real Klippy process. | Distinguish the factory and use an unambiguous member name. Validate from upstream process startup through the first guarded file. |
| 2. Ownership and race review | Replacing a pending selection, reusing a confirmation, accepting a late worker response, reopening a changed file, or retrying a possibly started print can release the wrong job. | Bind work to a job ID and opened file identity, hold the G-code mutex at commit, recheck pose and deadline after the native open, journal the dispatch boundary, and disarm confirmations on withdrawal. Exercise competition, cancellation, changes and abrupt process death. |
| 3. Reliability and compatibility | Generic response timestamps can advance on a cached frame. A bed can move away and return to the saved XYZ while a camera is working. A bad secondary camera can hide behind a good primary. | Require capture metadata, differing bed pixels and a stable scene. Recheck Klipper's motion timestamp. Require every selected view. Fault-inject real HTTP camera responses and simulated motion. |
| 3. Small-object review | Six of 36 high-contrast three-grid-pixel-wide specks cleared the first matrix. | Add an overlapping 3 by 3 residual check. All 48 such cases held in the expanded matrix. Keep faint one-pixel and optically identical controls in the published totals. |
| 4. Usability and release readiness | Bare corner numbers were hard to verify. A dismiss-like action left a confirmation live. Native queue ownership and installer rollback needed end-to-end evidence. | Add a labeled setup preview, explicit Keep held, an observe-by-default profile list, bounded completed photos, instance backups and a protected fallback config. Click the controls in the released Mainsail client and exercise upstream queue transfer and native Git rollback. |
| 5. Failure and resource review | A parent process can die before cleaning a camera worker. A large test-image generator also polluted the initial process-memory measurement. | Give each worker its own deadline, reclaim expired private staging, limit camera concurrency, and measure the worker's post-exec Linux memory high-water mark. The slow-response and killed-worker tests kept the reader closed. |
| 6. Installation and protocol review | A Unix-socket notification can arrive before the requested JSON-RPC response. A manually assembled fixture had missed this in the installer readiness check. Retried native controls could also reach an idle parking macro after a held job had been canceled. | Match the reply ID within a bounded read and deadline. Run the normal installer and doctor on the disposable stacks. Suppress stale controls after cancellation, exercise preselection, and gate conventional start macros outside the reader. |

## Resource envelope

Across two five-inspection runs with two synthetic 1280 by 720 JPEG camera feeds, worker wall time was 1.19 to 1.29 seconds and its memory high-water mark was approximately 65 to 75 MiB. These measurements include worker startup, local camera I/O, the capture interval and image analysis. There is no persistent vision process between checks. The separate benchmark JSON reports camera-grid analysis time and peak memory of the whole benchmark, including its image generator. Low-power hosts, larger frames and slow cameras require measurement during the pilot.

## Continuation

The software release gate covers the supported file routes, configuration and pinned revisions described here. The owner controls pilot authorization and any public distribution. Record pilot trials separately by printer and plate. A new upstream virtual SD implementation, a new camera clock contract or a physical false clearance reopens the relevant review pass. Rerun the native stack, UI and regression matrix before promoting a replacement candidate.
