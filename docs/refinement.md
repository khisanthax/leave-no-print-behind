# Quiet-start review and validation

Historical evidence for the coordinate-based version. See [inspection regions and per-position acceptance](regions.md) for current behavior.

2026-12-12 · Development tree after [ed307f3](https://github.com/khisanthax/leave-no-print-behind/commit/ed307f3941c680c4fc0988f4dc2e9afc16697fe8) · Internal gate/worker ID `0.1.0-rc.2.dev`

**Software acceptance passed for the tested paths. Physical qualification is open.** The [five review passes](../LOGBOOK.md) are separate evaluations in this development session. The owner walkthrough used the ordinary controls and a browser fixture. It represents no external usability study or independent physical inspection. The [original candidate record](validation.md) remains available.

## Product decisions

| Owner experience | Decision and boundary |
| --- | --- |
| Install once | A fresh clone plus one installer invocation covers a standard running Linux instance. Use the existing printer-service account, Git, pip access and Python with venv. Multiple instances require selecting the intended data directory. An existing queue preamble still needs explicit reconciliation. |
| Mark the actual plate | A temporary setup workflow uses Moonraker’s normal authorization, camera registry and printer API. Mainsail macro prompts in 2.19.0 have text and buttons but no point picker. A single static page allows visual selection without calculated coordinates or an extra server. No upstream UI files are replaced. |
| Establish the park | Use existing supervised controls. The guard records machine XYZ, including any moving bed. It leaves the end macro and idle timeout untouched. A short cancellable settling wait handles immediate starts. |
| Commission a profile | Capture once the actual bed is empty. Confirm an owner-reviewed physical pilot separately. A successful new guided capture returns to observe mode. A stale previous decision cannot promote it. Legacy manual configuration is described in the [operator guide](operations.md). |
| Forget the guard | The commissioned match emits no LNPB status lines, dialogs or confirmation. Workers exist only on demand. A client can briefly show native Paused while the file is reserved at zero progress. Reporting idle could let another queue item compete. Reporting printing before admission could trigger external automation. |
| Remove a part | A potential obstruction brings up the filename and one primary action. **Bed cleared — Resume print** runs a fresh check. A listener that missed the warning can use native Resume. More options contains the diagnosis, cancel and physical override. The override still requires a short-lived second confirmation. |

## Evidence by exercise

The [lab instructions](testing.md) identify the two upstream revision pairs, browser assets and reproduction commands. Klippy, Moonraker, Update Manager and Mainsail ran real code on disposable instances. The Linux-process MCU, kinematics, actuators, print files, camera scenes and pilot decisions were fixtures. No commands went to a printer.

| Exercise | Observed result |
| --- | --- |
| [Unit tests](../tests/test_install.py) and protocol/vision tests | 15 passed. Included ambiguous discovery, busy and preamble conditions, rollback on partial writes, repeat installation, removal and a mocked multi-instance service restart with a changed process ID. |
| [First installation](../tests/install.py) | Passed from a clean local Git clone with no installer flags, a fresh private Python 3.11 environment, Pillow 12.3.0 and NumPy 2.4.6. Verified backups, Update Manager registration, Moonraker restart, Klipper configuration restart, readiness, setup GET, observe mode and no actuator dispatch. The test host lacked a system service provider. |
| [Browser](../tests/ui_browser.py) | Passed with Chromium, Mainsail 2.19.0 and the Moonraker-served setup sheet. Selected two cameras at 390 × 844, marked both quadrilaterals and captured references. Observe held the file. The fixture then simulated an approved pilot. A normal Files → Print produced zero new LNPB output records, including prompt events. |
| Held-file recovery | A visible synthetic obstruction left the reader closed at zero progress and dispatched no file commands. Dismissal and reopening did not release it. Native Resume still held while occupied. After clearing, one primary click caused at least four new snapshot requests and exactly the original five-command sequence. The browser also exercised the override dialog, withdrawal and cancellation. |
| [Two native stacks](../tests/stack.py) | Both passed. Tested native and slicer starts, selection, FIFO, pause/resume macro isolation, multiple views, queue preamble suppression, clock and camera errors, changed files, worker termination, cancellation, crash recovery, interrupted dispatch and missing-extra refusal. |
| [Lifecycle](../tests/workflow.py) | Passed. Simulated promotion persisted over reboot. Failed camera acquisition preserved the old reference setup. Recalibration rejected stale approval. Existing PRINT_END and optional completion photo were quiet. The camera request count stayed constant during the sampled idle interval. Cancellation withdrew a settling request. A real Klipper idle-timeout event cleared simulated homing through M84. The next request held with no attempted recovery motion. |
| [Reliability and resource sampling](../tests/reliability.py) | Passed profile persistence, missing/changed references, failed calibration, motion returning to the original pose, stalled input, resolution changes and one- and four-camera profiles. Five two-camera 1280 × 720 worker samples took 1.423–1.912 s with peak memory of 66,216–66,420 KiB on the lab host. These were worker measurements only. |
| [Updater](../tests/updater.py) | Moonraker discovered, refreshed, updated and rolled back the fixture using a local bare Git origin. No public release or tag was created. |

## Detection and residual limits

All 864 synthetic results matched the [original per-condition counts](synthetic-results.json). The rerun held all 384 visible hazards and all 240 unreliable scenes. All 144 intended empty scenes matched. **All 96 faint or optically identical controls were missed.** Image-pair analysis alone measured 20.83 ms median and 39.91 ms at the 95th percentile in that run. Camera and process startup time are additional. A timing-sensitive workflow run produced a stale-frame veto during concurrent testing. The isolated rerun passed. Freshness tolerances and detection thresholds remain unchanged.

Low contrast, unobservable material, glare, poor texture, camera shifts, shadows, misleading capture clocks and mechanically shifted axes remain concerns. No real-world false-alarm or miss rate follows from these fixtures. Preview access on the chosen reverse proxy, small-host resource margins, actual lighting, camera timing, safe repeatability, motor behavior and external automation still need the [physical pilot](pilot.md).

The project cannot promise interaction-free starts after a routine that disables motors or parks inconsistently. Remembering the last position, relying on an old image, extending idle timeout or automatically homing a machine of unknown state would change the approved behavior. Those alternatives remain outside this work. Any change to that policy requires owner review.
