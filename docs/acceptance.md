# Visual inspection acceptance and requirements trace

Historical results through [3cde873](https://github.com/khisanthax/leave-no-print-behind/commit/3cde8730213e16a5ad1cd0efd027797f654894c6). The shared-map and full-frame behavior described here has been superseded. See [inspection regions and per-position acceptance](regions.md).

The [current requirements trace](regions.md#completed-print-acceptance) supersedes the minimum-object pilot recommendation below. Use the [category tests](pilot.md#representative-completed-prints) for physical evaluation.

2026-12-12 · `0.1.0-visual.dev` · Baseline [5cf83c9](https://github.com/khisanthax/leave-no-print-behind/commit/5cf83c9ffd2caa11795490d67af72df6daeac2cb)

**The commissioned clear path passed in the lab. Physical qualification is pending.** An unqualified installation starts in observe mode. No physical printer, real camera, production queue or human pilot participated. Independent AI agents reviewed installation, ordinary use and the inspection code. The [logbook](../LOGBOOK.md) preserves their findings, unsuccessful attempts and corrections.

## Where to verify each requirement

| Owner brief | Implementation and checks | Decision |
| --- | --- | --- |
| 1, 3, 8 and 9 · Governance, reviewers, iterations and evidence | [Standing instructions](../AGENTS.md), [dated passes](../LOGBOOK.md), [handoff](../PROJECT_STATUS.md), [test instructions](testing.md) and [automation](../.github/workflows/verify.yml). The initial review used the supplied findings. No separate external report was available. | Complete with independent agent review. No human usability study. |
| 2, 6 and 11 · Quiet starts, native recovery and product purpose | [Admission and prompts](../lnpb/gate.py), [setup sheet](../setup/plate.html), [browser walkthrough](../tests/ui_browser.py). | Complete on the commissioned lab path. Physical reliability remains open. |
| 4 · Visual arrangement, combined visibility and fresh evidence | [Image comparison](../lnpb/vision.py), [coverage map](../lnpb/settings.py), [camera pairs and reference archive](../lnpb/worker.py), [geometry tests](../tests/test_visual.py). | Complete on synthetic cases within the declared optical limits. A map cannot prove physical coverage. |
| 5 · Transaction, qualification, compatibility and setup | [Installer](../scripts/manage.py), [timing detection](../lnpb/cameras.py), [setup route](../setup/lnpb_setup.py), gate and worker above. Fault injection and native qualification are listed below. | Corrected on supported paths. Automatic timing recognition is partial across camera products. |
| 7 · Realistic use | Scenario table below, [pinned lab](testing.md) and [pilot protocol](pilot.md). | Complete for software. Physical printers, actual overnight duration and ordinary human participation remain unverified. |
| 10 · Authority | [Operator boundaries](operations.md), [admission contract](architecture.md), Git history and scope review. | Local software testing and public source updates only. No physical changes or release. |

## What the operator experienced

Counts below are actions **added by LNPB**. The ordinary Print command, opening the provided link, setting up test equipment, physical changes to simulated scenes and reading instrumentation are excluded. Setup counts include choices and gestures within the sheet. A retry or prompt on an ordinary clear start would fail the interaction criterion. A lab pass means the engineering assertion and the stated product outcome were both observed within that fixture.

Setup actions select the views, declare the visible surface and record consent. Qualification and deliberate recovery actions use the owner-approved controls. Voluntary challenges exercised secondary controls and were unnecessary for routine printing. A new authorization for each unchanged clear job would contradict the brief. Counts for command-line operations describe the requested invocation. Repairs after unrecoverable faults and physical trial actions were not measured.

| Requirement and evidence | Engineering outcome | Product outcome and intervention |
| --- | --- | --- |
| [First installation](../tests/install.py) | A local origin, clean checkout and running processes exercised the no-flag installer. Dependency environment, backups, native updater registration, activation and readiness passed. | **Complete in lab.** One install command after cloning. Setup link printed. Zero manual config or service steps. |
| [Install errors](../tests/test_install.py) and [activation recovery](../tests/install.py) | Injected writes, pip failure, service rejection, lost connections, failed readiness, a missing setup page, a failed rollback write and a persistent recovery error. Compared prior files, links, service state and effective queue. | **Complete for recoverable failures.** Zero manual rollback actions. A persistent fault reports incomplete restoration and requires repair. Real service permissions and power failure remain unverified. |
| Queue preparation, online and offline | Installer checks ordered includes, main and fallback. Running service exercise verified restoration of the earlier queue routine. | **Complete for tested configs.** Zero actions for an empty routine. An existing routine requires one explicit decision to move it or permit disabling. Offline staging needs a later service start and verification. |
| Reinstall, upgrade and removal | Repeat install, older configuration migration, failed reinstall, native removal retaining profile data, and [Update Manager local Git refresh, update and rollback](../tests/updater.py) passed. | **Partial outside lab.** One requested lifecycle command per operation. The updater fixture changes a tracked file. A real firmware upgrade and recovery of external edits to the source checkout were outside the test. |
| [Browser setup](../tests/ui_browser.py) with one camera | Real Chromium, Mainsail 2.19.0, installer-provided route, 390 × 844 viewport, stationary unhomed machine. No print or move dispatched by setup. | **Complete in lab.** Nine taps through first capture. No console, JSON, XYZ calculation or clock choice. The fixture has two selectable cameras and chooses the overhead view. |
| Observe mode and approval | A clear view held the job without a reader. The browser opened the physical override, withdrew it and canceled. Simulated qualification was a distinct decision. | **Complete in lab.** Three voluntary challenge actions. Two setup taps to record assumed pilot approval and one link back to Mainsail. Physical approval is still required per real capture. |
| Combined coverage, side angle, corner head | A deliberately unseen cell appeared in review and kept promotion unavailable. Two views then covered each other’s hidden cells. The overhead view declared a corner head and a sample hidden from it. | **Complete in lab.** Gap exercise 12 setup actions. Two-camera recalibration 21, including three mask gestures covering 15 cells. These choices make blind spots explicit once. No percentage is treated as proof. |
| Alternate resting positions | Failed additional capture left the active approval intact. A successful addition retired it. Both arrangements subsequently matched. [Mixed camera arrangements](../tests/test_visual.py) did not match. | **Complete for shared outlines and masks.** Two optional taps plus one retry for the injected camera failure. A successful addition requires supervised requalification. Different projections need new outlines. |
| First print and consecutive print after removal | Both files dispatched their exact initial sequence, normal homing and the existing PRINT_END once. | **Complete in lab.** Zero added actions or LNPB output. The physical removal was simulated. |
| Native idle timeout, disabled motors, reboot and overnight return | The browser timed Print across M84, closed and reopened the UI after idle, and returned after a Klippy and software MCU reboot. Every matching unhomed start used fresh evidence. [Lifecycle test](../tests/workflow.py) also rebooted immediately after a completed file. | **Complete for the tested state changes.** Zero added actions. Overnight behavior is **partially tested** using an accelerated three-second idle interval. Actual overnight drift and a full host power cycle are unverified. |
| Outage, disturbance and lighting | A one-shot HTTP 503 on a two-camera start recovered silently. [Worker tests](../tests/test_visual.py) discarded the complete disrupted sample, rejected a new obstruction on retry and tested differing exposure. Persistent camera failure, frozen frames, stale input and a stalled transfer held. | **Complete for fixtures.** Zero added actions for transient recovery. Persistent faults require correcting the cause and a fresh check or deliberate override. A bare response timestamp still needs verified source semantics. |
| Prior object, one-view-only object and dismissal | Both obstruction challenges preserved the requested filename and closed reader. Native dismissal and Resume while occupied retained the same job. After clearing, each test observed four fresh worker requests and exactly one copy of the original six-command trace including PRINT_END. | **Complete in lab.** Remove the part, then one **Bed cleared — Resume print** click. Dismissal and the deliberately unsuccessful native Resume were two voluntary extra actions. |
| Slicer, file, legacy SD and queued requests | [Both native stacks](../tests/stack.py) exercised Moonraker, OctoPrint-compatible uploads/select, M23/M24, FIFO, a held first entry, automatic second entry, native pause/resume, cancellation, competing requests and crash recovery. | **Complete for supported APIs.** One recheck after removal, zero extra interactions for the next clear entry. These are API tests. No physical slicer or raw host stream was tested. |
| Guided, console, manual config, legacy data and restored files | [Native qualification tests](../tests/qualification.py) rejected a name-only grant, prior revision, restored evidence with preserved modification time and changed masks. Successful recapture retired approval. Failed capture preserved the previous calibration. | **Complete for tested state changes.** No extra ordinary action. Requalification after changing evidence is required. An exact rollback of the entire trusted system cannot be distinguished from the original system. |
| Fixed bed, moving bed and height changes | [Synthetic scenes](../tests/test_visual.py) model a fixed bed with a moving head, oblique views, shifted texture and a scaled image representing height. [Native motion tests](../tests/reliability.py) include an excursion and return during capture. | **Physically unverified.** A matching arrangement needs zero extra actions. Unknown arrangements require correction and recheck. Pin-free kinematics and projected images cannot validate a particular CoreXY, moving-Y or moving-Z machine. |

The [browser harness](../tests/ui.py) supplies the loopback proxy, controlled camera faults, scene swaps, software power-cycle fixture and read-only observations. The ordinary workflow uses the real UI. The native suites separately use G-code and API calls to isolate regressions. The optional completed-photo path is passive. The three-second idle configuration exists only in the browser fixture.

## Engineering results

All 40 unit tests passed. Both [Klipper and Moonraker pairs](testing.md) passed the eight native stack groups each. Installation, workflow, qualification, reliability and Update Manager suites passed. [Calibration fault injection](../tests/test_protocol.py) reproduced a changed filesystem timestamp after restoring the old archive. The correction preserved the old decision across settings reload and left a previously substituted archive unqualified. An unrecoverable storage fault can still require repair or recapture.

All 16 [browser checks](../tests/ui_browser.py) passed. Eight commissioned starts required zero extra actions or guard messages. A native **Paused** state can still appear briefly. Five [worker samples](../tests/reliability.py) on two synthetic 1280 × 720 JPEG feeds took 1.544–1.732 seconds and peaked at 67,736–74,280 KiB per process on this x86-64 lab host. These are process measurements. Real printer latency and resource use remain unknown.

## Detection evidence and limits

The [matrix](../tests/benchmark.py) checks both the historical bed comparison and the combined full-scene comparison against [the recorded seeds and counts](synthetic-results.json). This is one set of 864 scenarios evaluated two ways. The [two result tables](visual-results.json) match. The image-only benchmark excludes network timing, hardware and real optical conditions. The pair timing field measures bed checks alone.

| Ground truth | Held | Matched |
| --- | ---: | ---: |
| Visible previous objects and remnants | 384 | 0 |
| Unreliable, shifted or obscured views | 240 | 0 |
| Empty, brighter or dimmer with shadow | 0 | 144 |
| Faint single-pixel control | 0 | 48 |
| Optically identical control | 0 | 48 |

**The 96 matched hazard controls are misses.** A separate reviewer also demonstrated that one high-contrast grid pixel can fall below the original localized count test. The off-plate head regression now detects the specific displacements at contrasts 16, 20 and 24 that the earlier scene comparison missed. This does not establish a minimum detectable part, a real false-clear rate or a universal lighting envelope. Unknown objects may be visually indistinguishable. The full-scene check can also hold on changes outside the bed.

## Acceptance boundary

Software evaluation is complete for the tested paths. Deployment, release, license changes and new protective policies remain unapproved. Follow the [physical protocol](pilot.md) before considering any promotion. Measure the real sight lines, minimum collision-relevant visible object, motion repeatability, lighting changes, overnight stability, false holds, resources, restart permissions and actual first-command effects. The owner must explicitly approve any future coverage tradeoff. An unresolved gap remains in observe mode.

[Current handoff](../PROJECT_STATUS.md) · [Architecture](architecture.md) · [Reproduction instructions](testing.md) · [Historical candidate](validation.md)
