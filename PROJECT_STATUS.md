# Leave No Print Behind | Project status

Updated 2026-12-12 · `0.1.0-visual.dev` · **Inspection-region review in progress.** The table records the previous 3cde873 baseline. The new worker compares automatic or adjusted regions and individual position maps. Cross-arrangement veto, setup and upgrade reviews continue. Physical qualification remains pending. Keep new and upgraded installations in observe mode. No printer was accessed, no release was published and no license has been selected.

## Approved scope and architecture

Prevent a new local virtual SD print from starting on an occupied plate. The [Klipper gate](lnpb/gate.py) journals the request and holds the native reader closed. A [temporary worker](lnpb/worker.py) checks Moonraker queue preparation and compares fresh paired images of the plate and full scene. All selected cameras must agree on one qualified arrangement. Klipper checks motion during inspection, evidence age and file identity before dispatch. Absolute position and homing are optional. LNPB never moves hardware to inspect.

The [setup sheet](setup/plate.html) uses existing Moonraker access and camera registrations. The operator marks outlines and known blind areas on a shared physical map. An uncovered region prevents promotion. Additional resting positions share the same outlines and visibility map. A new reference retires the previous approval. Old name-only grants and bed-only archives require a new calibration and supervised qualification.

## Acceptance at handoff

| Criterion | Evidence and verdict |
| --- | --- |
| Install once and recover from failure | **Lab pass.** One command after cloning, setup link, backups, dependency environment, verified restart, rollback and removal. Existing queue preparation needs explicit reconciliation online or offline. System service permissions remain untested. |
| Configure without programming | **Lab pass.** Phone-sized Chromium setup used nine actions for one selected view and 21 for the complementary two-view example. Automatic timing works for recognized uStreamer metadata. Ambiguous clocks require verification. |
| Print silently after ordinary use | **Lab pass.** Eight commissioned starts in Mainsail 2.19.0 needed zero extra actions or guard messages. Includes unhomed, consecutive, motor disable, accelerated idle, software reboot, transient camera failure and two resting positions. Native Paused can appear briefly. |
| Recover the original job | **Lab pass.** Dismissal did not release. Both removals took one **Bed cleared — Resume print** click, four new frames and exactly one start of the requested file. |
| Regression coverage | 40 unit tests and 16 browser checks passed. Both native stacks, lifecycle, qualification, installation, reliability and local Update Manager update and rollback passed. See [scenario outcomes and evidence](docs/acceptance.md). |
| Real detection and overnight stability | **Unverified.** Of 864 synthetic cases, 144 clear scenes matched, 384 visible hazards and 240 unreliable views held. All 96 faint or optically identical controls were missed. Actual dwell time, host load, sight lines, repeatability, lighting and minimum visible hazard need physical trials. |

## Remaining work and approvals

A changed projection or an unfamiliar scene can hold a clear bed. Incorrectly marked coverage or deceptive timestamps can hide an obstruction. A persistent storage or service failure can require manual repair. Offline staging still requires startup and verification. Raw command streams, separate prep commands and external automation fall outside file admission. Private Klipper interfaces require upgrade testing.

Next is a [supervised cold marker-file pilot](docs/pilot.md) on one owner-approved printer. Test sight lines, smallest relevant objects, normal end routines, real overnight idle and restart, then check first-command behavior. Stop on a missed hazard or unexpected actuation. Owner approval is required for live access or changes, promotion of the exact calibration, accepting a coverage gap, changing protective policy, expanding scope, upstream work, production deployment, licensing or release.

Read [AGENTS.md](AGENTS.md) and the latest [logbook entries](LOGBOOK.md) first. See [architecture](docs/architecture.md), [operations](docs/operations.md) and [test reproduction](docs/testing.md).
