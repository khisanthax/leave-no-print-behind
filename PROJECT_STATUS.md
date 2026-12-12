# Leave No Print Behind | Project status

Updated 2026-12-12. **v0.1.0-rc.1 is ready for a supervised physical pilot.** The tested implementation is [50a56570fb12](https://github.com/khisanthax/leave-no-print-behind/tree/v0.1.0-rc.1). Public handoff work on main is documentation-only. Physical validation and production qualification remain open.

## Scope and architecture

The approved software milestone covers local virtual SD file admission, existing Moonraker cameras, native Mainsail controls and lifecycle tooling. The owner authorized public source publication and permanent handoff documentation. No project license has been approved.

[Klipper's gate](lnpb/gate.py) journals a pending file and reports it paused before opening a reader. A [short-lived worker](lnpb/worker.py) queries Moonraker and compares fresh images against a saved plate profile. All selected views must pass. The gate verifies the saved machine pose, motion history and file identity. The last Moonraker include disables pre-start queue G-code. The operator establishes the safe inspection pose. Observe mode requires physical confirmation even on a match.

## Acceptance and evidence

| Criterion | State on 2026-12-12 |
| --- | --- |
| First-command protection and file retention | Passed on two software stacks. Mainsail, Moonraker, slicer uploads, automatic FIFO and M23/M24 held the file. A successful recheck dispatched the original sequence once. |
| Inspection and controls | Simulated checks passed for one, two and four views, overhead and side profiles, saved XYZ, moving-bed checks, preview, calibration, completion images, cancellation and one-job confirmations. |
| Failure recovery | Camera faults, stale evidence, competing requests, changed files, worker death and printer restart retained or rejected requests as appropriate. An ambiguous start requires operator reconciliation. |
| Regression and lifecycle | 12 unit tests passed. Both native stacks, browser, reliability suite and Update Manager update/rollback passed. The original bundle installation and removal rehearsal is documented. |
| Detection characterization | The repeated 864-case matrix agreed with the original counts. All 384 visible-object cases and 240 unreliable views held. All 144 empty scenes matched. All 96 faint or optically identical hazard controls also matched. |
| Documentation and review | Six review passes, reproduction steps, operator recovery and a physical pilot plan are recorded. No open software blocker was identified for the supervised pilot within the tested scope. |
| Physical performance | Pending. Real cameras, host resource margins, actual machine repeatability, lighting, material visibility and safe end routines remain unverified. |

## Limitations and next action

**Automatic clearance can miss hazards.** Keep observe mode enabled for unqualified profiles. Physical blind spots, transparent or low-contrast residue, misleading capture clocks and undetected mechanical shifts remain credible failure modes. Existing simulator cases cannot estimate a real-world miss rate. Private Klipper helpers require compatibility testing after upgrades. Raw command streams, separate preheats and external automation fall outside the file guard. Check the final queue include after configuration changes.

The next milestone is an owner-approved, supervised [cold marker-file pilot](docs/pilot.md) on one identified printer. Record ground truth, per-profile misses and false holds, first-command traces and host resource usage. Stop on any missed collision-relevant sample or unexpected actuation. The owner must separately approve live printer work, automatic promotion, production deployment, scope expansion, upstream contributions, release publication and licensing.

Start with [AGENTS.md](AGENTS.md) and the latest [logbook entry](LOGBOOK.md). Consult the [architecture](docs/architecture.md), [validation report](docs/validation.md), [test instructions](docs/testing.md) and [operator guide](docs/operations.md) for details.
