# Leave No Print Behind | Project status

Updated 2026-12-12. **Software refinement validated in simulation. Ready for an owner-approved supervised pilot.** Main uses development ID `0.1.0-rc.2.dev`. The historical [v0.1.0-rc.1](https://github.com/khisanthax/leave-no-print-behind/tree/v0.1.0-rc.1) tag predates this work. No new release or physical deployment has occurred.

## Approved scope and architecture

Guard normal local Klipper virtual SD file starts silently. The [Klipper gate](lnpb/gate.py) journals the request, reports it paused and keeps the SD reader closed. The final Moonraker include blanks pre-start queue G-code. A [short-lived worker](lnpb/worker.py) checks the queue and compares fresh pairs from every required camera against a parked, empty reference. Klipper rechecks motion history, pose, freshness and file identity before admission. The [setup sheet](setup/plate.html) uses Moonraker’s existing authorization and API. Warnings and recovery use native Mainsail prompts. LNPB never positions the printer.

## Acceptance

| Criterion | Current evidence |
| --- | --- |
| Installation and setup | Passed a no-flag install on running software services and a two-camera visual setup in Chromium. Default observe mode, failed capture, persistence and requalification tested. The systemd-specific service request was mocked. |
| Silent commissioned start | Passed in Mainsail 2.19.0. No LNPB prompts or messages. The UI may briefly show Paused. |
| Obstruction and recovery | Passed. Reader stayed closed through dismissal and an occupied retry. One **Bed cleared — Resume print** click collected four new frames and dispatched the original sequence exactly once. |
| Approved protections and normal workflows | 15 unit tests, both upstream stack pairs, lifecycle, reliability and local Update Manager update/rollback passed. Covered slicer paths, native macros, FIFO, failures and restart recovery. |
| Detection | All 864 synthetic results reproduced. 384 visible hazards and 240 unreliable views held. 144 empty scenes matched. All 96 faint or optically identical controls were missed. |
| Physical performance and production release | Pending. Real cameras, materials, lighting, host resources, printer geometry, service permissions, reverse proxy and end routines remain unverified. |

## Limits and next milestone

Unqualified profiles must stay in observe mode. A lost or inconsistent park, including after idle motor disable, can require operator action. Reported coordinates cannot detect every mechanical shift. Insufficient camera detail and misleading timestamps can defeat detection. Private Klipper helpers require regression testing on upgrades. Raw streamed commands, independent preheats and external automation are outside file admission.

The next milestone is a supervised [cold marker-file pilot](docs/pilot.md) on one identified printer. Measure real false holds, misses, host cost and first-command behavior. Stop on a missed hazard or unexpected actuation. Owner approval is required for live work, automatic promotion, any protective policy change, scope expansion, upstream contributions, production deployment, release publication or licensing. No license has been chosen.

Start with [AGENTS.md](AGENTS.md) and [LOGBOOK.md](LOGBOOK.md). See [refinement evidence](docs/refinement.md), [architecture](docs/architecture.md), [operator instructions](docs/operations.md) and [test reproduction](docs/testing.md).
