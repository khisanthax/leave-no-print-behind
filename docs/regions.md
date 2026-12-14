# Inspection regions and per-position acceptance

2026-12-12 · `0.1.0-regions.dev` · Reviewed against [3cde873](https://github.com/khisanthax/leave-no-print-behind/commit/3cde8730213e16a5ad1cd0efd027797f654894c6)

**The commissioned workflows passed in the software lab. The product still needs a supervised physical pilot.** The [captured results](region-lab.txt) include 62 unit tests, both native compatibility runs, two clean browser installations and 31 browser checks. All 13 commissioned starts were silent. All seven held-file recovery challenges started the original file once after one click. The same software that rejected a moving spool on the baseline now ignores it outside the region.

## Scope and evidence

Five fresh AI reviewers contributed geometry, setup, independent browser QA, a further adversarial review and installer verification. The owner and final acceptance perspectives were applied separately. [Dated entries](../LOGBOOK.md) preserve the seven passes, failed approaches and reasons earlier tests missed defects. No independent human study or physical printer validation occurred. The [lab instructions](testing.md) identify the exact upstream pins. The MCU, kinematics, camera pixels and approvals were simulated. Klipper, Moonraker, Mainsail 2.19.0, Chromium and Update Manager ran real code.

| Owner brief | Where to verify | Verdict |
| --- | --- | --- |
| 1, 2, 8, 9 · Governance, roles and iteration | [Instructions](../AGENTS.md), [logbook](../LOGBOOK.md), [handoff](../PROJECT_STATUS.md) and Git history | Complete for software. Independent agents challenged separate assumptions. |
| 3 · Relevant scene | [Projection and comparison](../lnpb/vision.py), [region tests](../tests/test_regions.py), [setup](../setup/plate.html) | Automatic on tested upright projections. Optional correction for atypical views. |
| Separate geometry from background | [Automatic structure mask](lighting.md#automatic-structure-mask) and [displacement tests](../tests/test_background.py) | The plate and near rim always contribute. Either image can supply higher edges. Isolated simulated head and rail shifts and an above-plate tip still held. The two affected pairs now match against each reference. No new input or calibration. Physical qualification remains open. |
| 4 · Different arrangements | [Archive and matching](../lnpb/worker.py), [maps](../lnpb/settings.py), [qualification](../lnpb/gate.py), [visual challenges](../tests/test_visual.py) | Complete for tested maps and projections. Actual visibility requires physical verification. |
| 5 · Existing behavior | [Native stack](../tests/stack.py), [installation](../tests/install.py), [lifecycle](../tests/workflow.py), [reliability](../tests/reliability.py) | Passed supported lab entry points. |
| 6, 7 · Interactions and normal use | [Unmodified browser clients and scene fixtures](../tests/ui.py), [operator actions](../tests/ui_browser.py), table below | Passed lab interaction targets. |
| 10, 11, 12 · Evidence, authority and completion | [CI](../.github/workflows/verify.yml), [results](region-results.json), [architecture](architecture.md) and [pilot](pilot.md) | Verified software only. No deployment, release, scope or license change. |

## Completed-print acceptance

**Geometry addendum · 2026-12-14.** [Study, evidence and verdict](geometry.md) · [Method matrix](geometry-matrix.csv) · [Independent confirmation](geometry-confirm.csv). Prioritize substantial retained prints and correctly recognized removals at the original location. Keep general obstruction and structural checks. Fixed viewpoints and existing operation remain mandatory. Job geometry, progression, thumbnail evidence, automatic segmentation, surface return and multiple owner-verified references were evaluated offline. Separate binding, height, lighting and camera coverage remain necessary. Two absent outlines were recoverable, with no demonstrated improvement on verified job-linked removals. No change to admission or qualification. The 99% objective remains open.

**Real-image acceptance · 2026-12-13.** [Study and corrected chronology](real-evidence.md) · [Case outcomes](real-evidence.csv) · [Experimental code](../tests/real_evidence.py). Engineering checks passed. No added user actions, dependencies or changes to protection. Five occupied placements remain inconclusive for attribution. Ten localized alarms and three other interruptions on 22 repeated empty observations. No decision changed. Independent physical validation and the 99% target remain open. Keep the optional photograph passive.

**Evidence priority · 2026-12-13.** Real photographs and recordings now govern detector effectiveness. Keep timing, state and visible location evidence separate. Compare the same A, B and C inputs by camera, group observations by job and capture session, and report category detection, misses, inconclusive cases and empty interruptions separately. Simulated fixtures still guard software behavior. They cannot pass or fail physical effectiveness. No extra setup, recurring operator action, admission change or alteration of printer behavior is authorized by this change.

**Optional photograph · 2026-12-13.** [Offline three-image study](completion-study.md) and [tests](../tests/test_completion.py). Owner-authorized research only. Engineering verified the passive sheet format, preserved A/C holds and neutral fallback for missing, stale or mismatched context. Product acceptance for admission use failed. Repeated shadows can resemble a print and a vanished outline can hide relocation. Zero extra setup or routine actions. No mandatory capture, end-routine change, approval change or relaxation of freshness or coverage. Integration requires separate owner approval.

The [fixed-camera audit](robustness.md) updates the [lighting review](lighting.md). Engineering regression passed on rerun, with 13 silent starts and seven one-click recoveries. No mandatory interaction or change to the approved protection policy was added. Product acceptance remains open because of timing interruptions, sharp shadows, ambiguous geometry and low-contrast misses. The [December camera study](camera-acceptance.md) supersedes the original camera and image-comparison findings for `0.1.0-camera.dev`. Earlier laboratory results remain below.

The owner revised the detection priorities on 2026-12-12. These criteria supersede the earlier smallest-remnant requirement and the proposed 18-in-20 clear-bed rule. The physical results below remain open. The earlier software review and findings are preserved.

| Requirement | Where to verify | Evidence and acceptance |
| --- | --- | --- |
| Detect finished parts left before the next job. General print-failure monitoring is outside scope. | [Governance](../AGENTS.md#detection-priorities-and-acceptance) and [status](../PROJECT_STATUS.md) | Scope retained. The [worker](../lnpb/worker.py) selects a comparator at calibration. The file admission invariant is unchanged. |
| Judge width, length and height together. Cover bulky, tall narrow, wide low, long slim and open parts. | [Physical specimens and placements](pilot.md#representative-completed-prints) | All five categories await testing across finishes, angles, positions and lighting. A thin dimension never excludes a finished part. |
| Target **≥99% detection** under [qualified camera conditions](pilot.md#define-the-camera-conditions-before-testing). | [Occupied-bed scoring](pilot.md#occupied-bed) | Compare detected prints with all planned in-scope trials performed in each category and arrangement. Report misses and inconclusive decisions. No pooled accuracy or physical performance claim. |
| Distinguish image problems from detected parts. | [Occupied views](../LOGBOOK.md#occupied-camera-review), [empty controls](../LOGBOOK.md#empty-bed-controls), [worker](../lnpb/worker.py) and [image checks](../lnpb/vision.py) | At baseline, six references failed. [Real image evaluation](camera-acceptance.md#empty-controls-and-false-alarms) now distinguishes localized changes, stability, shifted scenes and incomplete pairs. Owner-staged occupied images produced changes in six angles across three placements. No qualified job trials. |
| Preserve uninterrupted printing and measure nuisance holds independently. | [Empty controls](pilot.md#verified-empty-bed) and [browser results](#friction-and-outcomes) | 13 silent commissioned starts in simulation. Measure false alarms, other interruptions, latency, extra actions and silent starts separately in the pilot. Actual rates unknown. |
| Begin with one pair and retain one-click recovery. | [First pair](first-screen.md#try-one-pair-then-decide), [commissioned checks](first-screen.md#only-after-review) and [lab record](../LOGBOOK.md#marker-rehearsal) | Software rehearsal passed. Both test requests canceled without dispatch. With simulated approval, an empty start needed zero extra actions. One recheck after removal dispatched the held marker once. Cancellations belong to testing. Real detection, interruptions and recovery remain unverified. |
| Accept missed remnants a few millimeters across. Keep ordinary detection active at every size. | [Synthetic breakdown](#synthetic-results-by-fixture) and [pilot review](pilot.md#stop-conditions-and-owner-review) | No size filter or extra operator interaction. New calibration-based comparison targets substantial changes. No physical detection limit has been established. Retain the misses as evidence without making scrap detection a promotion criterion. |

## Camera compatibility and real-image requirements

| Requirement | Evidence | Engineering and product verdict |
| --- | --- | --- |
| Use existing cameras and verify freshness automatically | [Reader](../lnpb/cameras.py) and [protocol tests](../tests/test_cameras.py) | [Native routes and action aliases](lighting.md) verified in software. Two sources provided advancing, timely capture clocks on their hosts. [Timed drain and reconnect tests](freshness.md) passed with no extra setup or routine actions. Four streams lack a verified age bound. [Six-view review](acquisition.md) found the retained JPEG after encoding. Prefer a timed snapshot. Compatibility remains partial. |
| Keep existing camera positions, infrastructure and normal parks fixed | [Owner constraint](../AGENTS.md#fixed-camera-environment) and [development plan](fixed-views.md) | No physical changes or new recurring actions. Only independently time-qualified views can supply coverage. |
| Assess complementary views using width, depth and height | [Shared-gap test](../tests/test_fixed_views.py) and [per-category results](fixed-views.md#6-quantifying-a-shared-blind-spot) | Complementary views improved detection. Both missed two simulated shallow panels in the gap. This does not establish a physical miss rate or permit incomplete coverage. |
| Establish one camera-only arrangement | [Screen and readiness verdict](acquisition.md#9-qualification-decision) | [Limited fixed two-view screen](fixed-views.md) ready. No complete physical coverage demonstrated. No extra calibration, automatic clearance or change to timing limits. |
| Smooth plates and ordinary markings | [Comparison](../lnpb/compare.py) and [JPEG tests](../tests/test_compare.py) | All 18 development repeats match. A broad reflection needs simultaneous coverage in the same position. Good under matched conditions. |
| Preserve outlines, color, texture and stable geometry | [Independent review](camera-acceptance.md) | The prior diagonal miss remains in the historical report. [Color, motion and faint-shape regressions](lighting.md) use matched empty controls. All physical categories remain open. |
| Avoid unnecessary holds under varying light | [Empty comparisons](camera-acceptance.md#empty-controls-and-false-alarms) | The [reference replay](lighting.md) improved from 0/12 to 12/12 matches across the main transition. The earlier transition increased from 2/12 to 4/12 [image matches](robustness.md). The additional two still require glare coverage. The first delay remains 10/12. Both diagnostic pairs with the shadow behind the gantry now match. Product acceptance remains open. |
| Preserve zero routine actions and one-click correction | [Browser protocol](testing.md) and [camera results](camera-acceptance.md) | No mandatory step added. One automatic recapture can replace a disturbed empty reference attempt. The owner authorized bounded retries. Browser workflow passed, live behavior unverified. |
| Preserve per-position approval through updates and rollback | [Saved models](../tests/test_archive.py) and [upgrade behavior](operations.md#upgrading-saved-views) | Existing comparisons stay bound to their captures. Baseline reader rejected the new format. |
| Audit substantial parts by shape across light and angle | [Lighting panels](lighting.md) and [scoring code](../tests/illumination.py) | Report misses and unverified holds in the full denominator, plus empty interruptions and independent controls. No physical rate yet. |

## Friction and outcomes

Counts are actions added by the extension. Print selection, opening the supplied link and physical scene changes are excluded. A tap or a drag counts once. The browser used 390 × 844 for setup and 1280 × 800 for Mainsail. It staged no console moves, injected no profile and used the installer’s advertised route through a loopback proxy. A normal clear start with an unnecessary interruption would fail acceptance even if the reader stayed closed.

| Scenario | Engineering observation | Product outcome, intervention and authority |
| --- | --- | --- |
| First installation | Two isolated fresh clones used the default installer, created the environment, registered the updater, restarted the processes and printed the setup route. | Pass. One install command after clone. No new configuration, restart or link-discovery action. |
| Failure and rollback | [22 installer tests](../tests/test_install.py) plus actual process restart and removal. Dependency, write, service, missing-page, readiness and rollback faults exercised. | Pass for recoverable faults. Zero manual recovery steps. Persistent storage or service failure can require operator repair. |
| Online and offline queue preparation | Both upstream parsers agreed with the revised installer on nested symlinks, wildcard, escaped names and fallback cases. Changes during Python preparation were caught. | Pass. Zero actions with empty preparation. Existing preparation retains the authorized choice to reconcile or explicitly disable it. Offline staging still needs startup and verification. |
| One camera | The sole registered view was preselected. Four taps located the plate. Automatic region and observe mode required no extra step. | Pass. Seven actions total. The old browser measured nine when choosing one of two. An old sole-camera path would have taken eight by code inspection. Only the merged position step is a direct UI saving. |
| Two cameras | Both selected, eight corners marked, three hidden-area gestures across 15 cells. Touch taps persisted after reload. | Pass. 19 actions on a clean installation. The earlier 21-action example was a recalibration. This is the first clean two-camera measurement. |
| Recalibration | Reloaded both cameras, timing, corners and hidden cells. A one-camera gap challenge also retained a custom region. | Pass. Identical two-camera recalibration fell from 21 to five actions. A deliberately changed single-camera map took six. Recapture requires the approved empty-plate and qualification decisions. |
| Region selection | A moving spool and stationary marker outside the default region did not interfere. After optional expansion the same marker held. | Pass. Zero mandatory region actions. Eleven voluntary actions exercised resetting, adding, removing, moving and saving points. The detailed plate remained active. |
| Other positions | Same coverage was reused after checking new photos. A failed addition preserved the prior decision. A successful addition retired it. | Pass. Two actions for unchanged coverage, as before. One deliberate retry followed the injected fault. No position action during ordinary printing. |
| Different blind spots | The head changed sides. Cell 7 became unseen only in the second position. After a targeted side-camera edit the first arrangement was unchanged. Mixed poses never cleared. | Pass. Six actions to add a changed map, six to repair only the test gap. No repeated drawing of other views. Existing approval remains unavailable while any gap is open. |
| Preview and authority | [Native qualification](../tests/qualification.py) rejected stale previews, moved positions, stale capture IDs, a restored archive and edited masks. Position-specific correction and new approval persisted across reboot. | Pass. Zero additional preview actions. A superseded view needs a fresh preview. Qualification is the existing owner decision for the exact calibration. |
| Observe and promotion | Browser observed a closed reader, opened the physical override, withdrew it and canceled. It simulated authorization separately. | Pass. Three deliberate challenge actions, two taps for pilot approval and one navigation back to Mainsail. Real approval was never given. |
| First, consecutive and post-removal print | Each accepted request ran the original six-command trace including normal homing and PRINT_END exactly once. | Pass. Zero extra actions, prompts or success messages. Existing end routines were left alone. |
| Idle, disabled motors and reboot | Started unhomed, crossed native M84 during inspection, reopened the page after motor disable and restarted Klippy and software MCU. | Pass for transitions. Zero added actions. Three-second fixture idle simulates the state after inactivity. Full overnight drift and a host power cycle remain unverified. |
| Camera fault, lighting and shadow | One-shot HTTP 503 recovered. The worker discarded disrupted pairs. Tested separately lit pale and purple heads, diffuse shadow and a four-pixel head displacement. Frozen, expired or unavailable evidence held. | Pass for tested fixtures. Zero actions on short recovery and matched light changes. Persistent failures need correction. A complete stable veto can still hold even if another camera disconnects. |
| Part left on bed, edge, head shift, one-camera-only hazard | Objects on either side, a near-edge sample, displaced head, mixed pose and selected marker held at zero progress. Each recovery collected new pairs and released the same sequence exactly once. | Pass. Remove or correct the cause, then one **Bed cleared — Resume print** click. Four solo and three dual recoveries used 2–8 fresh reads each. Extra pairs reflect a new inspection across idle transitions. |
| Dismissal | Closed the warning and tried native Resume while occupied. Neither opened the reader. | Pass. Two voluntary challenge actions, neither required for normal recovery. |
| Slicer, queue and cancellation | Both stack pairs exercised Moonraker, OctoPrint-compatible upload and select, M23/M24, automatic FIFO transition, competition, cancellation, crash recovery and interrupted dispatch. | Pass through supported APIs. One recovery after removal, no extra routine actions. External preheats and raw streams are outside admission. |
| Upgrade and removal | [Local updater](../tests/updater.py) refreshed, updated and rolled back. Reinstall and uninstall restored service configuration and retained private data. A previous full-frame decision could miss a head outside the new region and now stays in observe mode. | Pass in lab. One requested lifecycle operation. Reuse a single old view for review, recapture contaminated edges if needed. Shared legacy maps require individual captures. See [migration details](operations.md#upgrading-saved-views). |

## What the comparison proves

The eight independent camera projections covered all 144 modeled head centers at elevations of 0.2 and 0.4 bed widths above the bed. These are sample locations. An earlier expansion missed seven of 72 at the higher test height. A rolled camera with a much higher carriage needed optional correction. A plate-only comparison loses the off-plate head. Full-frame comparison holds on unrelated motion. This is why a projected default and an optional adjustment were chosen over mandatory drawing. A moving object or light change **inside** the selected area can still cause a hold.

## Synthetic results by fixture

The [matrix](../tests/benchmark.py) evaluates the same 864 scenes twice. The bed and combined region comparisons reproduced the [baseline](synthetic-results.json). Each row below counts one set of 48 scenes from [the combined results](region-results.json) for that fixture. The [scene generator](../tests/scenes.py) draws image changes without physical dimensions or height. In particular, `flat` is a low-contrast patch. It cannot validate a low-profile print.

| Fixture | Held | Matched | Interpretation |
| --- | ---: | ---: | --- |
| `large` | 48 | 0 | Visible patch |
| `flat` | 48 | 0 | Low contrast |
| `matching` | 48 | 0 | Plate color |
| `black` | 48 | 0 | Dark patch |
| `white` | 48 | 0 | Light patch |
| `red` | 48 | 0 | Colored patch |
| `small` | 48 | 0 | Small visible patch |
| `speck` | 48 | 0 | High-contrast speck |
| `faint_speck` | 0 | 48 | Missed |
| `optically_identical` | 0 | 48 | Missed |

**Empty-bed controls** produced zero false holds in 48 `empty`, 48 `brighter` and 48 `dimmer_shadow` cases. **Reliability challenges** held 48 of 48 times each for `poor_lighting`, `camera_shift`, `toolhead`, `changed_plate` and `glare`. These challenges earn no completed-print detection credit.

The 96 missed controls remain unresolved optical limitations. Their physical size is unknown. They cannot be dismissed as millimeter-scale debris or used to estimate a real miss rate. Separate source-edge tests include a row immediately outside the bed and the next row inside.

## Host observations

On this x86-64 software host five two-camera 1280 × 720 JPEG workers took 1.713–1.859 seconds and peaked at 68,032–79,104 KiB. Other tests ran concurrently. These observations do not establish performance on a smaller computer. Pair timings in the JSON measure only bed analysis.

## Offline feasibility trace, 14 December 2026

| Requirement | Evidence | Verdict |
| --- | --- | --- |
| Substantial finished parts across fixed angles | [Real job study](recognition.md) and [case ledger](paired-ledger.csv) separate visibility from removal. Five historical placements plus one different later job. | No qualified category rate or 99% claim. |
| Reduce unnecessary interruptions | One known wall-shadow reversal among 22 historical empty observations. Seven supplemental empty pairs unchanged by conditional review. | No independent clearance validation. Keep production decisions. |
| Recognize the actual object and confirm exposed surface | [Mask and retrieval comparisons](recognition-matrix.csv) and [optical decisions](optical.csv). Separated alignment from identity and surface overrides. | Useful localization, insufficient evidence of absence. |
| No added operator work | Manual silhouettes, optional toolpath projections, pretrained weights, training and compute remain offline. | Zero added product interactions, deployments or dependencies. |
| Correctness and privacy | Whole jobs reserved. Constant frames rejected. Private photographs, file identities, machine geometry and trained artifacts excluded from Git. | Research engineering checks pass. Admission, coverage and freshness unchanged. |

## Decision

Proceed only to the separately authorized [supervised cold pilot](pilot.md). Actual camera timing, lighting, coverage and occlusion at every position, machinery, system service permissions, host resources and overnight behavior are open. The [operator guide](operations.md) describes the compatibility boundaries. The 99% target applies to measured detection. It changes no runtime threshold, coverage check or commissioning decision.
