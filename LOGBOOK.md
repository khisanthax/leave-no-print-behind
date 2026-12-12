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
