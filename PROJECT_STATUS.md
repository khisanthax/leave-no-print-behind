# Leave No Print Behind | Project status

2026-12-12 · `0.1.0-regions.dev` · **Software acceptance passed for the tested paths. Physical qualification is pending.** No release, physical deployment or license has been approved. Start with [AGENTS.md](AGENTS.md) and the latest [logbook entries](LOGBOOK.md).

## Scope and current behavior

Prevent a new local virtual SD print from starting on an occupied plate. The [Klipper gate](lnpb/gate.py) journals the requested file, reports a native pause and keeps the reader closed. An on-demand [worker](lnpb/worker.py) checks camera timing, the Moonraker queue and fresh pairs of images. All views must agree on a single qualified resting position. Klipper rechecks motion, freshness and file identity before dispatch. No positioning, homing, heating or idle-timeout change is needed for inspection.

The [setup sheet](setup/plate.html) derives an inspection region from the bed outline. The operator can adjust it for unusual framing. The plate remains included. Each position has its own outlines, inspection regions and hidden cells. One camera may cover an area hidden in another. An unseen cell in any position leaves the profile in observe mode.

**Upgrading** from the prior full-frame version requires review of the new geometry before promotion. Single-position references can reuse the saved map. A bright edge in an old crop may require recapture. Previous shared multi-position maps can suggest initial outlines but cannot qualify individual arrangements. See [upgrade guidance](docs/operations.md#upgrading-saved-views).

## Acceptance and limitations

| Criterion | Current evidence |
| --- | --- |
| Installation and recovery | Default installation, activation, verified rollback, reinstall, local Update Manager and removal passed. Both pinned parsers checked existing preparation. Real system service permissions remain untested. |
| Setup and reuse | Fresh phone-sized browser setup took seven actions for one camera and 19 for two. Same two-camera recapture took five. Region adjustment is optional. No routine interaction was added. |
| Quiet commissioned starts | 13 silent Mainsail starts, including background motion, motor disable, consecutive prints, short camera failure and simulated reboot. Native Paused may appear briefly. |
| Obstruction recovery | Seven held requests resumed their original file exactly once after correction and one click. Dismissal alone left the reader closed. |
| Software regression | 62 unit tests and 31 browser checks passed, plus both native stacks, lifecycle, qualification, reliability, installer and updater suites. [Requirements and results](docs/regions.md) · [Lab output](docs/region-lab.txt) |
| Detection | 144 empty scenes matched. 384 visible hazards and 240 unreliable views held. **96 faint or optically identical hazards were missed.** No physical detection limit is established. |

An incorrect outline, hidden object, deceptive timestamp or missing optical signal can defeat inspection. Motion inside a selected region can cause false holds. A higher or rotated parking view may require adjustment. Persistent disk or service faults can require manual recovery. External preparation and raw command streams are outside file admission. Repeat [compatibility tests](docs/testing.md) when private upstream interfaces change.

## Next milestone

Obtain approval for one [supervised cold marker-file pilot](docs/pilot.md). Verify the smallest hazardous object, sight lines for each resting position, lighting, host load, actual overnight idle, restart and first-command behavior. Stop on a miss or unexpected actuation. Owner approval is required for live access or changes, promotion of an exact calibration, accepting a coverage gap, changing protection or scope, upstream work, deployment, release or licensing. See the [architecture](docs/architecture.md) for assumptions.
