# Leave No Print Behind

[Current status](PROJECT_STATUS.md) · [Development logbook](LOGBOOK.md) · [Contributor instructions](AGENTS.md)

Request a print as usual. On a commissioned profile, Leave No Print Behind silently compares fresh camera views of the parked bed with an empty reference. If all checks pass, Klipper starts the original file. If something appears to be on the plate, Mainsail holds the print before its first command.

**Development build for supervised testing.** Every new setup starts in observe mode. A matching image still needs physical confirmation until the owner approves the supervised trials for that profile. Transparent residue, faint specks and hidden objects can escape detection. The [validation record](docs/validation.md) covers software simulations and synthetic images.

## Install on an approved pilot host

Use the printer services’ non-root Linux account, a working virtual SD installation, a local Moonraker socket, Git and Python 3.9+ with venv and package access. The usual layout is one `~/*_data` instance and a Moonraker checkout at `~/moonraker`. Finish or cancel jobs, pause the queue and inspect the machine first. Installation restarts services.

```sh
git clone https://github.com/khisanthax/leave-no-print-behind.git ~/leave-no-print-behind && python3 ~/leave-no-print-behind/scripts/manage.py install
```

The installer discovers Klipper, creates a private Python environment, backs up edited configs, registers the guard, setup page and Update Manager, restarts running services and checks readiness. Existing configurations, nonstandard paths, offline staging and rollback are covered in the [operator guide](docs/operations.md).

## Set up once

Open `/server/lnpb/setup` at your normal Mainsail address. Moonraker serves this one-time setup page. It uses the existing printer API and requires browser access to the camera snapshots.

1. Select the existing cameras that each see the entire usable plate.
2. On a physically clear machine, use your usual supervised controls to establish the preferred inspection position. Match the end of a normal print, including the bed position. Select **Use current position** once all axes are homed and still.
3. Tap the four corners of each raw camera view clockwise from the top left. Check that the outline includes the far edge and any purge area.
4. Look at the actual plate, remove any residue and choose **Plate is empty — Capture references**. Successful capture saves the profile. Return to Mainsail.
5. Complete the [supervised physical pilot](docs/pilot.md). Only after approval, reopen setup and record the decision under **Supervised qualification**. Recalibration returns that profile to observe mode.

## When a print is held

Remove the obstruction and choose **Bed cleared — Resume print**. LNPB takes new images and starts that same file once a commissioned inspection passes. Closing the warning leaves the print held. Native Resume also runs a new check.

| Control | What it does |
| --- | --- |
| Recheck | Retries an inspection after a position or camera issue is resolved. |
| More options | Shows the detailed reason, cancellation and a one-job physical override. Inspect the entire plate before confirming the named file within 30 seconds. |
| Keep held | Withdraws the current confirmation or pending check. |
| Native Cancel | Drops the held request without calling a park macro. |
| `LNPB_STATUS` | Reopens a dismissed warning and prints the job ID. |

The native UI can briefly show **Paused** during inspection. A restart, motor disable or different park can require a physical check. LNPB never moves, homes, heats or probes to establish the pose. See [position recovery](docs/operations.md).

Normal mid-print pause, resume, cancellation and end routines continue on an admitted file. The guard protects Mainsail starts, Moonraker file starts and uploads, OctoPrint-compatible slicer uploads/select-and-print, job queues and `M23`/`M24`. Prep macros belong **inside the saved file**. A host that streams separate G-code lines provides no file-request boundary. Configure such a slicer to upload and print through Moonraker. [Admission contract and upstream sources](docs/architecture.md)

For camera clocks, plate changes, optional finished photos, Update Manager, rollback, uninstallation and fault recovery, use the [operator guide](docs/operations.md). To reproduce the software tests, use the [lab instructions](docs/testing.md).
