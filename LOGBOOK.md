# Leave No Print Behind logbook

Append entries in chronological order. Correct earlier findings with a new dated entry that identifies the affected record. The [current handoff](PROJECT_STATUS.md) is maintained separately.

## 2026-12-11 | Initial development cycle reconstructed on 2026-12-12

The original repository contains a single implementation commit [50a56570fb12](https://github.com/khisanthax/leave-no-print-behind/commit/50a56570fb12d27185194bd12f969c2ab70fa5e5) and its annotated tag `v0.1.0-rc.1`. The sequence below follows the original request, development session and [review report](docs/validation.md). The pass headings describe review activities within that cycle. Separate pass commits, individual timestamps and an external reviewer are undocumented. All printer exercises in this cycle used disposable simulations.

### Objective and design investigation

The owner requested a local guard that preserves an incoming print until the build plate has been checked, before heat, homing, probing or movement. It had to fit existing Klipper, Moonraker and Mainsail workflows, handle moving beds and multiple cameras, and require no separate dashboard, service or cloud account. The authorized milestone ended with a candidate for a supervised physical pilot. Live changes and upstream modifications were outside the cycle.

Inspection of Mainsail, Moonraker and Klipper traced normal file starts, slicer uploads, queue transitions and legacy SD selection. A slicer start macro can follow heating commands. A UI-only check would miss direct or queued requests. Moonraker can also run transition G-code before requesting the next file. Klipper lacked a public veto between opening the file and scheduling the reader. See the [pinned upstream sources and admission sequence](docs/architecture.md).

### Pass 1 | Integrated proof of concept

The implementation took ownership of normal file-start commands in [the Klipper gate](lnpb/gate.py). A held request is journaled and represented as paused without an open reader. A final [Moonraker include](config/lnpb-queue.conf) suppresses queue preambles. The integration uses stock Moonraker's Unix socket and native Mainsail prompts. Private Klipper SD helpers became an explicit compatibility dependency. The simulated queue deliberately specified an earlier heater command. The command trace showed that the final include suppressed it.

The developer selected an on-demand [worker](lnpb/worker.py) with Pillow and NumPy to isolate network and vision work from Klipper's reactor. [Camera discovery](lnpb/cameras.py) and [comparison](lnpb/vision.py) use paired snapshots, a per-camera quadrilateral, a 256 × 256 grid, bounded illumination correction and texture checks. Each configured camera must pass. This avoids a persistent vision server and makes a secondary camera failure visible.

### Pass 2 | Critical integration and ownership review

Real Klippy startup exposed a macro factory in the lookup results and a naming collision with the callable statistics hook. Skipping the factory and renaming the stored print statistics object restored readiness. Review also identified races involving concurrent selections, replacement files, delayed results, duplicate confirmations and uncertain starts after a crash.

The gate binds the request to a file revision and short-lived job identity, verifies the opened descriptor and pose under the G-code mutex, and journals dispatch before resume. A recovered hold gets a fresh ID. Interrupted dispatch requires reconciliation. [Native stack tests](tests/stack.py) demonstrated a single winner for simultaneous starts, rejection after file changes, cancellation during capture and recovery after process death. Native resume and cancel macros that could move hardware are intercepted while held.

### Pass 3 | Camera reliability and compatibility

Source inspection showed that a changing HTTP response time can accompany old imagery. The worker checks capture clocks, freshness and differences in decoded bed pixels. The gate rechecks motion history because the bed can return to its original XYZ during capture. Fault injection covered frozen, stale and disconnected cameras, profile changes, toolhead occlusion, motion and position loss. An early compatibility check expected an outside-park reason while the simulator was still settling. Waiting for the measured motion queue to settle made the two cases distinguishable.

The first 612-case sweep missed 6 of 36 high-contrast specks. Adding an overlapping 3 × 3 residual test and two more seeds yielded 48 holds in 48 such trials. Six seeds were reused. The [expanded 864-case record](docs/synthetic-results.json) contains 384 visible-object holds, 240 degraded-view holds and 144 empty-bed matches. All 48 faint single-pixel samples and 48 optically identical controls matched the reference. The latter controls model absent visual evidence. These misses limit automatic clearance.

### Pass 4 | Operator experience and release readiness

The implementation added a labeled preview for checking corner placement, a second override confirmation and an explicit Keep held action to withdraw pending authority. Each plate defaults to observe mode until individually listed for automatic release. [Installation tooling](scripts/manage.py) backs up configuration and handles the fallback config, rollback and shared extra links. The released Mainsail client ran in headless Chromium. The test selected a file, clicked Print, rechecked, opened the override dialog, kept the file held and canceled. [Update Manager testing](tests/updater.py) exercised discovery, update and rollback against a temporary local Git origin.

### Pass 5 | Failure recovery and resource use

A camera trickling bytes could outlive a parent process. The worker gained an independent deadline and cleanup of expired private staging. Capture concurrency was bounded. Fault tests retained the request after a worker kill or timeout. The initial memory estimate included the synthetic camera parent's peak. Sampling each worker after exec gave approximately 65–75 MiB and 1.19–1.29 seconds per two-camera inspection in the original software lab. [Resource methodology](tests/reliability.py)

### Pass 6 | Installation and protocol review

The installer readiness check encountered an unexpected socket response. The parser now handles unrelated notifications and fragmented JSON-RPC replies within bounded time and size. The harness runs the real installer and doctor at startup. Duplicate controls following a cancellation were made inert, preselection handling was tested, and registered conventional start macros were restricted to an admitted reader. Removing the required extra prevented Klipper readiness. Both native software combinations passed. The original release cycle also verified a clean bundle clone, dedicated worker installation, updater activation and removal. [Lab reproduction](docs/testing.md)

### Candidate handoff and interpretation of scope

Autonomous decisions included saving a known stationary machine pose instead of generating a park move, making completion photos passive and optional, allowing manual release only for a specific job, and requiring a physical check by default. Start protection applies to admitted virtual SD files. Separate console commands, host-streamed jobs and independently triggered automation have no equivalent file boundary. The original proposal described these outcomes broadly and left the architecture and thresholds open. No physical detection rate or unattended-use qualification follows from the software evidence.

## 2026-12-12 | Public repository and permanent handoff

The owner authorized public GitHub publication and documentation. The authenticated personal account matched the original commit and tag's GitHub noreply identity. Review of all original tracked paths, content and metadata found only text, synthetic fixtures, loopback addresses, public upstream references and a local test identity. Gitleaks reported zero findings on the original history. No private camera captures, proprietary payloads or approved project license were identified. The original commit and annotated tag were retained.

Created [the public repository](https://github.com/khisanthax/leave-no-print-behind), established this append-only record and [living status](PROJECT_STATUS.md), updated [session governance](AGENTS.md), and documented cloning the tested tag. This cycle changes documentation only. The next milestone requires a separately approved physical pilot.

### Publication regression results

The 12 unit tests passed. The primary and compatibility runs of `tests.stack` both passed, including the missing-extra refusal. The Mainsail v2.19.0 browser workflow, `tests.reliability` and the local Git update/rollback exercise passed. All 864 benchmark decisions reproduced the original per-condition totals. Five two-camera worker readings ranged from 1.558 to 1.822 seconds and 66,200 to 66,428 KiB during concurrent lab runs. These are separate observations from the initial resource measurements. The [test guide](docs/testing.md) identifies the software revisions and commands. No live printer participated.

### Publication verification

An anonymous clone of [81f74f3](https://github.com/khisanthax/leave-no-print-behind/commit/81f74f3096cd6403734d36b6b492a65e8a4cf51a) matched the local commit, complete tree and original annotated candidate tag. Git integrity checks passed. GitHub reported public visibility and main as the default branch. All three handoff documents returned HTTP 200 without authentication. The 36 tracked text files passed the local path and internal link review. Gitleaks found no secrets in either published commit. The source, tests, configuration and evidence under docs matched the original candidate.

## 2026-12-12 | Quiet-start refinement, baseline ed307f3

### Pass 1 · Product alignment

Reviewed the gate, worker, vision and camera contracts, settings, installer, lifecycle, native controls and test harnesses against the revised brief. First remove the unconditional reservation dialog, progress chatter and release notification. Bring fresh evidence to the foreground on a hold. Then replace hand-entered geometry and separate restart, updater and doctor steps. Preserve the reader boundary, native queue ownership, exact parked pose and all-view decision. Check end routines, settling, lost homing, stale views, requalification and idle cost in subsequent passes. No release or physical work was authorized.

Removed reservation, progress and release messages and the initial prompt. Optional automatic completion capture now logs failures privately. Recheck dismisses the active hold and runs the usual decision again. Secondary actions sit under More options. A short cancellable wait lets existing movement settle before testing the same pose. Twelve unit tests and both pin-free native stacks passed this revision.

### Pass 2 · Owner walkthrough

Walked through a new install, camera setup, ordinary print and interrupted start from the operator’s perspective. Mainsail 2.19 macro prompts lack an image picker. Coordinate entry, config file edits and multiple command-line setup steps would still prevent ordinary use. Added a single Moonraker-served framing sheet using the existing authenticated API, no new listener or continuous analysis. It stages the existing position, marks corners visually, captures fresh references, starts in observe mode and separates owner-approved supervised promotion. A default install now discovers one instance, prepares the environment, backs up configs, integrates Update Manager, restarts and checks readiness. The running-process installation rehearsal passed, as did local Git updater refresh, update and rollback.

The first browser walkthrough passed setup and silent printing but a simulated object caused a frame disagreement. That hold showed only Recheck. Classified this as a possible obstruction for presentation, keeping the original veto and detailed reason. In the rerun, Chromium passed narrow-screen two-camera setup, simulated promotion, zero LNPB output on a commissioned match, dismissal without clearance, blocked Resume and one-click continuation of the same file with four fresh frames. The pilot flag in this fixture is simulated. No physical qualification occurred.

### Pass 3 · Technical and reliability review

Reviewed admission, queue ownership, worker freshness, camera compatibility, optional completion photos, setup persistence and the installer against both upstream trees. Native progress could show the last file’s 100% during a new hold. Clear only the idle reader counters and leave the reset event at dispatch. Bind guided pilot decisions to a successful capture so a stale browser cannot promote a recalibrated profile. Failed camera capture leaves the old setup in place. When adding an otherwise absent Update Manager base section, leave system package updates off.

The new workflow test first hit a frame freshness veto under concurrent lab load. The veto stayed intact. A rerun got past capture but exposed that the pin-free fixture lacked Klipper’s motor-disable command. Loaded the stock stepper-enable extra without physical pins. The corrected run verified a simulated owner decision across reboot, a failed capture, stale decision rejection, observe mode after recalibration, normal PRINT_END, quiet optional photos, a constant idle camera count, settling, cancellation and loss of homing through native idle timeout. A browser rerun verified zero prior-file progress on hold. The 864 synthetic outcomes matched the baseline exactly. See the [refinement report](docs/refinement.md) for remaining tradeoffs.

### Pass 4 · Product acceptance and revision

Replayed install through qualification, ordinary printing, a retained request and recovery from dismissal. A matching observe-mode inspection still led with Recheck, inviting a pointless repeat, and reopening a dismissed warning could lose its primary action. Made the existing two-step physical confirmation directly accessible on observe matches, retained the original hold reason and controls when returning from the menu, and added a link to existing Mainsail controls in the position step. Commissioned success remains silent. Closing the warning does not grant clearance.

Added tests for ambiguous discovery, active-job and queue-preamble handling and the reported system service ID. The first mocked service test hit an unmocked duplicate queue RPC. Removed the redundant call while retaining the same effective check in the idle preflight and doctor. All 15 unit tests passed. Both upstream stack regressions and the revised Mainsail browser exercise passed, including an observe-mode print and recovery after reopening a warning. The remaining differences from the ideal are native Paused status, availability of verified position and the need for a supervised pilot.

### Pass 5 · Final acceptance and handoff

Reassessed the complete flow against the owner’s brief. The standard install was rerun from a clean disposable clone with fresh dependencies and running software services. The lifecycle run, reliability suite and real Moonraker update and rollback against a private fixture origin all passed again. Five 1280 × 720 two-view workers measured 1.423–1.912 seconds and 66,216–66,420 KiB. These numbers describe the lab only. The [refinement report](docs/refinement.md) records acceptance by path, test boundaries and rejected alternatives. The [test guide](docs/testing.md) includes reproduction steps. Reviewed the staged files, privacy patterns, local Markdown links, original history and existing tag. Ruff and whitespace checks passed. Gitleaks found no secrets in the project directory.

The commissioned path met the simulated interaction goals. The guard remains passive and keeps every existing optical, position and file-admission decision. Native Paused can briefly appear. A different end pose, unverified coordinates or lost homing can still interrupt a new print. Remembering a pose after motor disable, changing the user’s end routine or moving automatically would need owner review. No live access, physical promotion, release, license or new protection policy was undertaken. Next is the separately authorized supervised cold pilot.

## 2026-12-12 | Visual inspection and ordinary use

### Pass 1 · Owner representative, fresh code and QA reviewers

The owner replaced absolute coordinate eligibility with visual verification and authorized complementary views, supported clock discovery, short retries, transaction recovery and exact calibration approval. Reviewed governance, prior evidence and the findings supplied for [5cf83c9](https://github.com/khisanthax/leave-no-print-behind/commit/5cf83c9ffd2caa11795490d67af72df6daeac2cb). No separate review was present in the attachment, repository issues, commit comments, linked PRs or Git notes. Reviewers were separate AI agents. No independent human study occurred.

A pin-free baseline experiment calibrated twice through the legacy path. Both results reported automatic true and no capture ID. M84 triggered an unverified-position hold. Camera outage produced an immediate HTTP error. Mocked restart failure left configuration changed. The installation reviewer independently reproduced residual links, config and offline queue suppression despite six passing installer tests. QA found privileged G28, direct API recovery and a hard-coded setup URL in the former walkthrough. Code review confirmed the worker discarded the rest of the scene. Requiring a post-idle hold was a product failure. Revised session rules and prepared an explicit queue fixture and normal simulated idle/end routines. All findings require correction or qualification evidence before acceptance.

### Pass 2 · Architecture and implementation

The engineering pass replaced homing and absolute coordinate admission with stationary, fresh full-scene and plate comparison. Eligibility now uses one coherent arrangement across all frames, visual coverage declared on a shared physical map and capture-specific authority for guided, manual and appended references. Legacy name-only approval has no effect. The original optical residual checks still cover marked head areas. Camera acquisition can repeat one brief failed or disturbed set. Generic response timestamps remain ambiguous. The parallel installer revision brought service activation inside rollback and reconciles offline queue preparation explicitly.

The first two-stack runs passed selection, blocked challenges, file identity, FIFO and crash tests. A new immediate reboot test found a completed file could recover as interrupted before the optional photo timer. Retiring its journal synchronously at native completion fixed the failure. The rerun passed after M84 and reboot. Browser QA found a second race when M84 occurred inside clearance. A new complete sample after an idle transition passed the timed browser case. No inspection starts movement. The first 31-test unit run passed after the installer tests were adapted to explicit queue consent. A reviewer found a fractional mask tile could count hidden black pixels as glare. Corrected visible-pixel statistics and added regression coverage. A second review has identified a low-contrast off-plate head miss and a confounded resolution test. Further product evaluation remains open.

### Pass 2 continued · Transaction and lifecycle engineering

The independent installation reviewer reproduced failures before editing [the installer](scripts/manage.py). All 18 installer unit tests now pass, covering rollback during dependency preparation, writes, restart, readiness, dropped service connections, a retryable recovery failure and persistent recovery failure. The initial real-service rollback attempt queried Klippy while it was still connecting. Waiting for its ready or recoverable state fixed the race. Disposable service tests passed a no-flag install, post-readiness failure with byte-identical restoration, repeat install, verified removal retaining private settings, and a missing setup page causing automatic recovery. Queue preparation requires consent online and offline, including fallback and included routines. The real service simulation used a configuration restart. System service recovery was mocked. The [operator guide](docs/operations.md) explains partial failure, staged operation and external checkout boundaries.

### Pass 3 · Ordinary-user walkthrough and acceptance challenge

The fresh browser reviewer removed developer parking, console recovery, hard-coded setup URLs and prefilled browser geometry. An installed checkout now advertises the route exercised through a loopback Mainsail proxy. The first walkthrough reproduced a refusal to set up while unhomed. A later run crossed M84 just before outlining and another during recovery. Bounded setup settling, a refreshed idle clock for an unchanged staged location and fresh inspection after an idle event corrected those interruptions. A direct Moonraker fallback now points back to the normal frontend port.

Chromium with Mainsail 2.19.0 passed 16 checks on the disposable host. Eight file starts required zero guard interactions and emitted zero LNPB messages, including unhomed first use, consecutive printing, idle transitions, software reboot, a transient outage and both accepted head arrangements. One click recovered each of two retained requests, using four newly counted frames in each run. Dismissal and native Resume while occupied kept the same job held. An unseen cell kept the profile in observe mode. A failed extra capture kept the prior decision. A successful one required requalification. Setup used nine taps in the supplied one-camera walkthrough but 33 for a two-view recalibration with 15 hidden cells. The long selection sequence warrants simplification. Idle was accelerated, hardware simulated and pilot decisions simulated.

### Pass 4 · Independent QA, new challenges and corrections

A separate reviewer moved a low-contrast synthetic head outside the projected plate. The first scene detector missed a 170-pixel displacement with a 24-level contrast. Added a local edge comparison and challenged 6, 48 and 170 pixel shifts at contrasts 16, 20 and 24. Initial exposure compensation then caused a false hold when the bed brightened and the rail stayed constant. Comparing both raw and compensated edges corrected it. Black or white regions that look like clipping now keep the obstruction recovery action. Specific thresholds describe these fixtures only.

A resolution test had left the reference timestamp changed, causing an earlier veto. Recalibrate first to reach the intended camera identity comparison. Added [native approval challenges](tests/qualification.py) including a restored file with its old modification time, a manual geometry edit, an older name-only grant, manual recalibration and a gap. All passed. [Visual unit tests](tests/test_visual.py) exercised coherent and mixed positions, alternate projections, partial fields, declared head masks, transient pair replacement and persistent vetoes. The 39-test run passed. The same 864 cases were evaluated using bed-only and full-scene checks. Both count tables matched the historical outcomes including 96 optically unresolved misses. No physical reliability inference is warranted.

The browser walkthrough showed that marking 15 cells individually was excessive. A rectangle gesture reduced the example from 33 actions to 21. The first rerun exposed an old failure message during a successful recapture. The reactor can serve a query between attempts. Keeping calibration status active while settling corrected the problem. All 16 browser checks then passed, including both additional-position decisions and both single-click recoveries.

### Pass 5 · Critical engineering and scope review

Reviewed [the QA revision](https://github.com/khisanthax/leave-no-print-behind/commit/ce98bf1), worker timing and geometry, command ownership, install transactions, setup, tests and operator instructions against the approved changes. Removed the retired name-based grant from new printer configs. Kept the upgrade fixture explicit so it still challenges old grants. Avoided an unconditional 80% rule, automatic positioning, guessed camera clocks, added services, repeated coverage prompts and changes to normal end routines. The physical pilot must test what can actually be seen.

A fault injected after replacing the reference reproduced a lost decision even when recovery restored the old file. The backup link and rename changed its filesystem change time. [Recovery](lnpb/gate.py) now refreshes that field only for a previously valid record with matching original device, inode, size and modification time. The worker still verifies the exact archive digest. [The regression](tests/test_protocol.py) failed before the fix, then passed for both an intact and a substituted reference, including reload. All 40 unit tests and Ruff checks passed. The install, native stack, lifecycle, qualification, reliability and local updater runs passed. Rechecked affected paths after this correction. A persistent fault can prevent restoration, and a complete host snapshot rollback cannot be detected locally.

Added a read-only [CI workflow](.github/workflows/verify.yml) with a pinned checkout action for the unit suite and both synthetic decision tables. Kept lab dependencies outside the installed product. Updated the [operator guide](docs/operations.md), [physical protocol](docs/pilot.md) and [reproduction steps](docs/testing.md). The two real service processes in the lab use a simulated MCU. Real service-manager permissions and optical performance remain outside this pass.

### Pass 6 · Final product acceptance

Revisited the complete journey from checkout and activation through commissioning, a normal print, inactivity, an obstruction, restart and removal. Reconciled the [requirement and interaction record](docs/acceptance.md) with the actual browser events, native traces, fault tests and [benchmark output](docs/visual-results.json). Updated the [living handoff](PROJECT_STATUS.md) to retire the former absolute-coordinate limitation. Historical reports remain tied to their original revisions. No further unauthorized checks, alerts or hardware activity were introduced.

After the [rollback correction](https://github.com/khisanthax/leave-no-print-behind/commit/3bdd97c) the 40-test unit suite, both native stack pairs, qualification and lifecycle exercises and 16 browser checks passed. The installer provided the setup link. The one-view example took nine actions and the complementary example took 21. The eight commissioned starts needed no extra action or LNPB output, including return from accelerated motor idle and restart. The two object cases retained the original request and each took one action after removal. The five two-camera worker samples took 1.544 to 1.732 seconds. The optional photo did not change admission. A transient failure was silent. A persistent camera fault and a new blind spot still require attention.

The tested software paths meet the intended interaction goal. Real usability, actual overnight drift, service permissions and optical coverage are unverified. The matrix held all 384 visible hazards and 240 unreliable cases and accepted all 144 clear cases. It missed 96 faint or optically identical controls. Neither a complete map nor a high synthetic count can establish a physical detection limit. An 80% rule would leave unknown cells. A new policy or a promise of unattended reliability would go beyond the evidence. The next milestone is an owner-authorized, supervised [cold marker pilot](docs/pilot.md). There is no live access, deployment, release, licensing decision or physical promotion in this cycle.

## 2026-12-12 | Inspection regions and independent arrangement coverage

### Pass 1 · Owner representative, independent geometry and operator review

Started with a clean [3cde873](https://github.com/khisanthax/leave-no-print-behind/commit/3cde8730213e16a5ad1cd0efd027797f654894c6) and its governance, implementation, tests, [acceptance record](docs/acceptance.md) and historical reports. Three fresh AI agents were assigned geometry, UI and browser QA. These are software reviews without human participants or hardware. The supplied external findings were treated as claims to reproduce.

The real worker in the two-view VisualAcceptance fixture first accepted a clear pair. Adding a bright rectangle at x 4–43, y 55–130 on the 480 × 360 side image outside the bed then raised Obscured. The independent reviewer reproduced both a stable relocation and a moving ellipse, yielding a hold and a failed retry. An archive with two positions stored one map per camera. Changing the top map from cells 0–2 to 3–4 made the next addition fail with a configuration mismatch. In a separate phone-sized Chromium fixture, Recalibrate discarded the camera selection, four corners, partial rectangle, two hidden cells and clock. Add gave no preview.

The previous matrix varied the plate and exposure with a fixed background. Its alternate-head test reused one mask, and the UI counted first setup without challenging a reload. Those tests could all pass despite an unnecessary interruption or needless re-entry. Updated the standing review method to vary those factors independently. No implementation change at this stage. Baseline fails product acceptance.

### Pass 2 · Product and engineering solution evaluation

The browser reviewer also reproduced a native hold on the baseline after a normal commissioned start. A simulated orange ellipse moving beside the plate at x 0–19 with the plate starting near x 38 caused “Bed — Scene changed during capture”. One unwanted interruption, zero physical obstructions. The controlled comparison used the original installer, Mainsail and setup route with only a camera fixture change.

Bed-only comparison discards the known off-plate head check. Keeping every pixel rejects the negative control. In eight simulated projections a first expansion missed 7 of 72 head centers at 0.4 bed widths above the plate. A taller extension based on aspect and projected width covered all 72 in that exercise. Higher or rolled views can still fall outside it. A swept outline included unrelated spool pixels. Chose a default derived region plus optional adjustment on the existing image instead of a mandatory second polygon, a new editor screen or a recognition model. Always retain independent bed inspection. Require no region action on the standard setup path.

A single common map cannot distinguish different occlusions. Taking the union across positions would borrow visibility. Marking every possible hidden cell in all positions would lose useful coverage. Stage the existing map as a suggestion on a current snapshot, let the operator adjust only differences and bind each resulting layout to its own fresh reference within one approved archive. Compare complete arrangements on a single set of captured pairs. A change or gap applies to the active qualification. Inferring a real blind spot from a texture difference alone is unreliable. A new mandatory percentage or extra approval for each matching print was rejected. Implementation and negative controls are still needed.
