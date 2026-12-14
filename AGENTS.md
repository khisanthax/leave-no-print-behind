# Leave No Print Behind

## Start every session

Read this file, [PROJECT_STATUS.md](PROJECT_STATUS.md) and relevant entries in [LOGBOOK.md](LOGBOOK.md), including the latest handoff, before beginning work. Check the current branch, local changes, upstream tracking and applicable nested instructions. Respect the approved scope and current milestone. Work autonomously within those boundaries.

This directory is a standalone extension. Keep upstream checkouts, virtual environments, captures and simulator logs outside version control. Work on local software and disposable simulations only. The owner authorized public repository publication and pushes of verified, in-scope work. Obtain explicit approval before accessing or modifying a live printer for a pilot, changing printer configuration, moving hardware, deploying, expanding scope, contributing upstream, publishing a release or choosing a license.

The admission invariant is that an unapproved job has no virtual SD reader and cannot dispatch its first command. Each new file request needs its own decision. Require fresh paired evidence and a coherent qualified visual arrangement with combined coverage of the collision-relevant plate. Coordinates are supplementary. Lost homing alone cannot veto a visual match. Preserve settling, in-flight motion and file checks. Never assume a prior pose, ignore unknown occlusion, move to inspect, change idle settings or edit an end routine. Bind owner approval to the exact calibration and relevant configuration across all setup paths. Preserve observe mode until supervised physical qualification.

Maintain the upstream compatibility contract in docs/architecture.md, operator instructions in README.md and docs/operations.md, and the current requirements trace in [docs/regions.md](docs/regions.md#completed-print-acceptance). Preserve the original candidate evidence in docs/validation.md. Record each review pass, its corrections and the tests run before declaring a candidate. Use the physical pilot protocol separately. Keep the vision worker out of Klipper's event loop.

## Fixed camera environment

The owner has fixed the existing cameras, positions, angles, infrastructure and ordinary parking behavior. Some mounts cannot move. Adapt LNPB to those conditions. Do not prescribe moving or buying cameras, changing parking positions, adding services or introducing routine user actions. Supersede earlier suggestions to widen the physical view. Evaluate each printer independently.

Measure complementary views of the same physical placement at the same resting position. Consider width, length, height, visible sides, occlusion, glare and the weakest locations. Report map gaps, modeled blind spots, actual misses, empty alarms and inconclusive results separately. A detection in one view cannot validate a different position or a missing acquisition. Untimed views can inform offline evaluation only. Keep all existing freshness, coverage and approval checks. Any alternative qualification rule requires evidence and explicit owner approval before implementation. Follow the [fixed-view plan](docs/fixed-views.md).

## Detection priorities and acceptance

LNPB primarily detects a completed print left on the build plate before the next job starts. General print-failure monitoring and exhaustive filament-debris detection are outside scope. Judge a part by its width, length and height together. Give a tall narrow part, a long rail and a broad low panel the same attention as a bulky part. Never use footprint, height or a single dimension alone to dismiss a print.

Target **at least 99% detection of substantial completed prints under qualified camera conditions**. Use this target when reviewing each substantial category. Report the counts and rates by category and camera arrangement, with misses and inconclusive results visible. Report false alarms on verified empty beds and interruptions of normal printing separately. Never pool them into an accuracy score. Preserve silent commissioned starts and one-click recovery. Use the [physical scoring protocol](docs/pilot.md) and [requirements trace](docs/regions.md) when judging evidence.

Missing a remnant only a few millimeters across is an accepted limitation. Let ordinary image comparison detect small objects when it can. Never filter them out or tune solely for synthetic speck scores. Do not introduce extra complexity, mandatory safeguards, warnings or false alarms to catch scraps. Retain small-object tests and report their actual results separately. This priority change grants no authority to weaken existing admission checks or to access a printer.

## Real-image evidence comes first

The owner's 2026-12-13 directive supersedes earlier reliance on generated scenes for detector effectiveness. Use actual camera evidence to choose, improve and qualify methods. Keep synthetic regression and fault tests, with separate results. Never insert artificial objects into primary validation photos.

Preserve private originals and their hashes outside Git. Record capture order, observed state, job identity and status, appearance, configuration, uncertain timing, occlusion and control provenance. Check archived labels against job intervals. A filename, a completed job, a first or last frame, or a file timestamp alone cannot establish bed state. Separate evidence of removal, retention, a different job and an actual pre-start check.

Lock development and reserved sets by whole job and capture session, across views. Keep reused references and previously inspected evidence explicit. No holdout tuning. Count a placement once. Run each candidate and the existing comparator on identical inputs, pair controls under comparable geometry and light, and retain every exclusion and inconclusive case. Distinguish persistence of a pattern from object attribution and from an admission decision. Report gaps in real evidence. Keep visual review materials private and publish only anonymized outcomes, code and documentation. Preserve the fixed environment and all admission protections.

## Lighting and calibration evidence

Keep separate development and validation sets. Once a case influences an implementation decision, move it to development and reserve fresh evidence. Pair each occupied challenge with a verified empty control under comparable light and geometry. Keep every occupied trial in its category denominator. Credit only a localized detection with a passing control. Count an occupied match as a miss and an unattributable hold as inconclusive. Separate empty alarms, other interruptions, retries, latency, memory and operator actions. Repeated frames and angles of one placement cannot increase the physical sample size.

Challenge each image change on both empty and occupied scenes, including a lighting transition, shadows, color-only changes, smooth and textured surfaces, transparent or translucent parts and displaced hardware. Exercise the complete reference path and the inspection boundary. See the [lighting review](docs/lighting.md). Preserve comparator selection in approved archives in both upgrade directions. Never learn from unknown beds, substitute a download clock for exposure time, or infer live qualification from replay.

## Review, record and publish

For every inspection arrangement preserve a distinct set of camera outlines, visible cells and inspection regions. Reuse the current map as an editable suggestion. Never borrow visibility from another position. Keep the whole image for calibration, compare the bed and relevant structures, and keep any extra outline optional. An unrelated background change that interrupts a clear start is a product defect. Confirm coverage and structure visibility in the physical pilot.

Challenge the baseline before implementing a fix. Vary surroundings independently of the bed, then vary the head, projection, obstructions and occlusions independently across arrangements and cameras. Include contrasting tests on both sides of inspection boundaries. Compare user actions before and after each workflow change. Record why a prior review missed a defect, what test would have caught it and what remains physically unverified. Give reliability, simplicity and minimal interaction priority over extra features.

Design for an owner who forgets the guard exists. A commissioned match needs no LNPB prompt, success message or operator action. A possible obstruction gets one prominent fresh-inspection action in Mainsail. Keep overrides secondary. Prefer existing controls, a one-time setup and an idle background footprint with no dashboard or persistent analysis service. Never modify PRINT_END or move hardware to achieve this.

The owner authorizes simulation and software corrections including visual geometry, complementary views, bounded silent retries, camera compatibility, discoverable setup and transactional activation. Preserve existing queue preparation unless the operator explicitly reconciles it. Verify recovery after failed activation. Obtain approval before changing other protection, accepting a coverage gap, adding a mandatory check or warning, expanding scope, promoting a physical calibration or publishing a release. Keep optional ideas separate.

Use distinct owner, ordinary operator, engineering, independent QA, critical review and final acceptance perspectives. Use fresh reviewers when requested and available. Distinguish agent reviews from human evidence. Base tests on intended outcomes. Exercise installation and real interfaces without hidden setup actions, privileged homing or edited test profiles in the ordinary user path. Record fixture interventions separately. A passing test that expects a gratuitous hold fails product acceptance. Record added interactions, necessity, authorization and both engineering and product verdicts in the requirements record. Retest the entire affected workflow and repeat review after meaningful corrections. Preserve intermediate commits with their evidence.

1. Review changes critically for bypasses, stale state, loss of position, concurrent requests and failure recovery. Correct findings in scope and repeat relevant regression tests using [the lab guide](docs/testing.md). Run the native stack for admission changes and the browser or updater suite for affected integrations. Record failures, skipped checks and reasons.
2. Append a dated entry to LOGBOOK.md for significant work, decisions, alternatives, failures, fixes and verification. Include evidence paths, known revisions, unresolved questions and the next action. Preserve earlier entries. Append a correction that references the original when evidence changes. Never silently discard findings or misrepresent results. Distinguish code inspection, simulation, synthetic images and physical observations.
3. Update PROJECT_STATUS.md whenever state changes. Keep it concise and accurate about acceptance, remaining limitations, approvals and the next milestone. Commit documentation alongside the corresponding implementation changes.
4. Review the staged diff, history and artifacts for private data, credentials, images, licensing and unrelated changes. Push completed, verified work to the project GitHub repository and verify the remote revision. Preserve existing history and tags. If access or verification fails, record the exact remaining work for the next session.


## Expanded offline research grant of 2026-12-14

The owner authorizes local research with free pretrained weights, isolated experimental dependencies, open implementations, local training, CPU and GPU use. Check licensing, provenance, integrity and resource cost. Use existing authorized access for read-only searches and copies of relevant archived printer media, job records and G-code, and read-only camera evidence on the previously authorized printers. Leave originals intact. Never send private evidence to external AI services. Keep network details, credentials, source filenames, private photos, annotations, galleries, recordings and weights outside the public repository.

See the [offline feasibility record](docs/recognition.md) for the reviewed limitations. Research annotations and experimental decisions are offline only. No charges, new product dependencies, changed completion storage, routine user steps, live changes, promotion, policy changes, release or production integration. Any such change requires a separate decision. Compare segmentation and recognition independently on real jobs. Distinguish object visibility from verified persistence, removal and positive surface return. Include independent review, at least seven substantive passes and verification of any corrections.


## Geometry research addendum of 2026-12-14

Study substantial completed prints at their original location or after removal. Defer dedicated relocation, rotation matching and moved-object tracking. Preserve general obstruction detection across the whole inspection area. Use job-bound extrusion geometry, thumbnails, growth observations, verified empty references and fixed-camera projections as offline hypotheses only. Measure planar and height error separately. Do not infer that the disappearance of a predicted shape establishes an empty bed.

Use only documented verified empty observations. Never learn a reference from an uncertain scene, an ordinary camera frame, a first layer or a successful start. Exclude self-matches, future images, repeated sessions and related targets from independent validation. Report reference availability and abstentions. Neither missing geometry nor missing completion evidence should cause a new routine interaction. No product changes are approved.

For [geometry research](docs/geometry.md), record toolpath repeat status separately from unique recording identity. Evaluate a context-only crop and mask-only control before crediting identity matches. Track changes to the reader, fitted views and prompts between cohorts. Keep the physical capture, visible outline, inferred object identity and clearance decision separate.

## Temporary evidence recorder

The owner's December 14 authorization covers a time-limited workstation process for the previously approved read-only cameras, history, positions and G-code, with nightly curation of recorder-owned idle copies. Keep all inputs, reports, exports and the local configuration private. Protect active, transition, changed and uncertain evidence. Validate deletion on disposable data and keep an audit manifest. Never manage existing PrinterNVR files. A separate decision is required for persistent installation, changing PrinterNVR, live modifications or admission use.
