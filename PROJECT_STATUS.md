# Leave No Print Behind | Project status

2026-12-14 · `0.1.0-sampling.dev` · **Observe mode only. Fixed cameras. Limited two-view screen ready. Full coverage unresolved.** No release, physical deployment or license has been approved. Start with [AGENTS.md](AGENTS.md) and the latest [logbook entries](LOGBOOK.md).

Expanded offline research authorized. Keep product decisions unchanged pending review of real-job evidence.

## Scope and current behavior

Keep existing cameras, mounts, angles, infrastructure and normal parking positions fixed. No routine user actions. See the [lighting and texture audit](docs/robustness.md) and the [current development plan and per-arrangement results](docs/fixed-views.md).

The priority is to catch a substantial completed print left on the plate before the next local virtual SD job. Assess width, length and height together, including tall narrow parts, long rails and broad shallow panels. General failure monitoring is outside scope. A few-millimeter remnant may be missed. Small objects remain eligible for ordinary detection without extra checks or alerts.

The [Klipper gate](lnpb/gate.py) journals the requested file, reports a native pause and keeps the reader closed. An on-demand [worker](lnpb/worker.py) checks camera timing, the Moonraker queue and fresh pairs of images. All views must agree on a single qualified resting position. Klipper rechecks motion, freshness and file identity before dispatch. No positioning, homing, heating or idle-timeout change is needed for inspection.

The [setup sheet](setup/plate.html) derives an inspection region from the bed outline. The operator can adjust it for unusual framing. For saved comparisons the automatic region keeps the plate, its upper margin and structural edges in either image. Explicit outlines and within-pair motion checks keep their full region. Each position has its own outlines, inspection regions and hidden cells. One camera may cover an area hidden in another. An unseen cell in any position leaves the profile in observe mode.

**Upgrading** preserves the stored comparator choice. The automatic scene mask changes for all methods. Recapture retires approval. An older worker will reject a format 4 archive. Upgrading from the prior full-frame version requires review of the new geometry before promotion. Single-position references can reuse the saved map. A bright edge in an old crop may require recapture. Previous shared multi-position maps can suggest initial outlines but cannot qualify individual arrangements. See [upgrade guidance](docs/operations.md#upgrading-saved-views).

## Acceptance and limitations

| Criterion | Current evidence |
| --- | --- |
| Installation and recovery | Default installation, activation, verified rollback, reinstall, local Update Manager and removal passed. Both pinned parsers checked existing preparation. Real system service permissions remain untested. |
| Setup and reuse | Fresh phone-sized browser setup took seven actions for one camera and 19 for two. Same two-camera recapture took five. Region adjustment is optional. No routine interaction was added. |
| Quiet commissioned starts | 13 silent simulated Mainsail starts, including background motion, motor disable, consecutive prints, short camera failure and simulated reboot. Native Paused may appear briefly. |
| Obstruction recovery | Seven simulated held requests resumed their original file exactly once after correction and one click. Dismissal alone left the reader closed. |
| Software regression | 135 unit tests passed. The unchanged detector passed the 864-case benchmark in the lighting cycle. Both native stacks, workflow, qualification, reliability, installer, updater and 31 browser checks passed during the cycle. Earlier [timeout and read failures](docs/robustness.md#8-regression-and-limits) remain a performance risk. [Requirements and results](docs/regions.md) · [Lighting and camera review](docs/lighting.md) |
| Substantial completed prints | **Target ≥99% detection under qualified camera conditions. Physically unverified in every category.** Report [detections, misses and inconclusive results](docs/pilot.md#occupied-bed) separately for each category. New empty references can use measured camera noise and local color, shape and scene comparisons. Existing archives retain their original comparator, including individual positions. Dense adaptive captures add an area-sampled comparison without extra setup. [Archive behavior](docs/operations.md#upgrading-saved-views). |
| Real camera images | [Owner-staged scenes](docs/camera-acceptance.md) produced localized changes on all three placements across six angles. One reference needed a second pair. Each provisional map left 28/64 cells unverified. No full-coverage calibration. [Host-side timing](docs/lighting.md) passed on three successive frames from each of two cameras. [Buffered MJPEG recovery](docs/freshness.md) now skips a short queue of verified old frames. The old startup image waited after encoding. Four feeds have no verified acquisition bound and remain preview only. |
| False alarms and uninterrupted printing | **Release blocker.** [Audited real-image results](docs/real-evidence.md) supersede earlier bed labels. Historical software replays follow. All 18 session repeats matched. The main lighting transition improved from 0/12 to 12/12 matches. The first delay still matched 10/12. The earliest reference across the main transition improved from 2/12 to 4/12. Both recovered pairs still need glare coverage. Both previously held [wall shadow pairs](docs/lighting.md#automatic-structure-mask) now match both references. Sharp shadows, reflections, the bright band beneath the rail and changed hardware still cause holds. [Breakdown](docs/lighting.md#delayed-real-image-replay). Live interruption rates remain unknown. |
| Optical limits | The [synthetic breakdown](docs/regions.md#synthetic-results-by-fixture) retains the 48 faint and 48 optically identical misses. Earlier tests missed one noisy rail. Earlier panels localized 24/24 per category. A newer [independent challenge](docs/robustness.md) missed a matched post, rail and bracket against low-contrast grain. [Development panels](docs/lighting-results.txt) include unverified controls and disturbed pairs. Pixel controls have no measured physical size. No field detection rate follows from them. |

An incorrect outline, hidden object, deceptive timestamp or missing optical signal can defeat inspection. Motion inside a selected region can cause false holds. A fixed view can have a blind spot at a normal park. Persistent disk or service faults can require manual recovery. External preparation and raw command streams are outside file admission. Repeat [compatibility tests](docs/testing.md) when private upstream interfaces change.

## Next milestone

Use [USB 2 with its existing opposite view](docs/fixed-views.md#8-development-plan-and-qualification-proposal) for a camera-only diagnostic. Study a broad low part at the uncertain near edge first. Compare the timed view and the untimed offline evidence separately. Viewer-only go2rtc links now support previews. No new timing qualification. A synthetic panel vanished between two partial fields even when a tall post stayed visible. No physical blind-area percentage is established. Full coverage and freshness remain mandatory.

The [first cold screen](docs/first-screen.md) remains a separate milestone. After authorization and preflight, try one empty request and one with a finished bracket. Expand to four more shapes only if clean. The marker sequence passed a [software rehearsal](LOGBOOK.md#marker-rehearsal). No physical job trials have run. One-click release and silent starts require separate commissioned evidence.

Obtain approval for one [supervised cold marker-file pilot](docs/pilot.md). Test representative finished parts across locations, angles and resting positions. Pair occupied trials with empty-bed controls, including overnight idle and restart. Review substantial misses and nuisance holds separately. Owner approval is required for live access or changes, promotion of an exact calibration, accepting a coverage gap, changing protection or scope, upstream work, deployment, release or licensing. See the [architecture](docs/architecture.md) for assumptions.

## Offline completion-photo study

**Keep completion photos passive.** The [offline three-image comparison](docs/completion-study.md) recovered a partially visible post and a faint panel in one synthetic view. It cleared none of six empty alarms and added no detections in private replay or independent QA. A shadow can persist after removal. A vanished outline can conceal a moved print. The installed JPEG lacks a reliable job and pose binding. No setup or admission change. Integration requires owner approval.

## Real-image priority

[Evidence and next steps](docs/real-evidence.md) · [Anonymized ledger](docs/real-evidence.csv). Genuine observations govern effectiveness. Synthetic cases are regression checks. An active job invalidates two earlier empty labels. In 34 real-image comparisons the offline contour and texture signals changed no decision. Five occupied placements localized, with zero observed misses and all five inconclusive for strict attribution. Of 22 empty observations, nine matched, ten raised localized alarms and three had other interruptions. Neither 29 archived jobs nor a later retained job yielded an independent pre-start sequence with a matched removal control.

Keep the photo passive. Reserve whole new jobs and capture sessions with verified empty, completion, retention and removal evidence. The limited camera-only diagnostic is separate from admission qualification. No release or deployment.
