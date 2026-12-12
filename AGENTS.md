# Leave No Print Behind

## Start every session

Read this file, [PROJECT_STATUS.md](PROJECT_STATUS.md) and relevant entries in [LOGBOOK.md](LOGBOOK.md), including the latest handoff, before beginning work. Check the current branch, local changes, upstream tracking and applicable nested instructions. Respect the approved scope and current milestone. Work autonomously within those boundaries.

This directory is a standalone extension. Keep upstream checkouts, virtual environments, captures and simulator logs outside version control. Work on local software and disposable simulations only. The owner authorized public repository publication and pushes of verified, in-scope work. Obtain explicit approval before accessing or modifying a live printer for a pilot, changing printer configuration, moving hardware, deploying, expanding scope, contributing upstream, publishing a release or choosing a license.

The admission invariant is that an unapproved job has no virtual SD reader and cannot dispatch its first command. Each new file request needs its own decision. Camera failure, abandoned work, uncertain geometry and lost machine coordinates must hold the job. LNPB never positions a printer. The operator owns the physical inspection and existing end routine.

Maintain the upstream compatibility contract in docs/architecture.md, operator instructions in README.md and docs/operations.md, and the release evidence and remaining work in docs/validation.md. Record each review pass, its corrections and the tests run before declaring a candidate. Use the physical pilot protocol separately. Keep the vision worker out of Klipper's event loop.

## Review, record and publish

Design for an owner who forgets the guard exists. A commissioned match needs no LNPB prompt, success message or operator action. A possible obstruction gets one prominent fresh-inspection action in Mainsail. Keep overrides secondary. Prefer existing controls, a one-time setup and an idle background footprint with no dashboard or persistent analysis service. Never modify PRINT_END or move hardware to achieve this.

The owner authorizes software refinements and simulations within existing protection. Preserve observe mode and supervised per-profile qualification. Document conflicts such as lost homing. Obtain approval before changing protection in either direction, introducing a mandatory check, warning or restriction, adding a feature outside scope, promoting a physical profile or publishing a release. Keep optional ideas separate. Evaluate the whole product after substantial changes, including installation, first use, silent success, recovery and regression evidence.

1. Review changes critically for bypasses, stale state, loss of position, concurrent requests and failure recovery. Correct findings in scope and repeat relevant regression tests using [the lab guide](docs/testing.md). Run the native stack for admission changes and the browser or updater suite for affected integrations. Record failures, skipped checks and reasons.
2. Append a dated entry to LOGBOOK.md for significant work, decisions, alternatives, failures, fixes and verification. Include evidence paths, known revisions, unresolved questions and the next action. Preserve earlier entries. Append a correction that references the original when evidence changes. Never silently discard findings or misrepresent results. Distinguish code inspection, simulation, synthetic images and physical observations.
3. Update PROJECT_STATUS.md whenever state changes. Keep it concise and accurate about acceptance, remaining limitations, approvals and the next milestone. Commit documentation alongside the corresponding implementation changes.
4. Review the staged diff, history and artifacts for private data, credentials, images, licensing and unrelated changes. Push completed, verified work to the project GitHub repository and verify the remote revision. Preserve existing history and tags. If access or verification fails, record the exact remaining work for the next session.
