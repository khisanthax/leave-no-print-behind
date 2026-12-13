# Leave No Print Behind

[Current status](PROJECT_STATUS.md) · [Development logbook](LOGBOOK.md) · [Contributor instructions](AGENTS.md)

Leave No Print Behind checks for a finished print left on the bed before the next job starts. Request a print as usual. On a commissioned profile, it silently compares fresh views of the plate, toolhead and nearby printer structures with a qualified empty scene. If all checks pass, Klipper starts the original file. If something appears to be on the plate, Mainsail holds the print before its first command.

**Development build for supervised testing.** The [physical target](docs/pilot.md) is at least 99% detection of substantial completed prints under qualified camera conditions. This includes tall, narrow parts and wide, flat prints. Physical performance and false-alarm rates are unmeasured. Small scraps can be detected, but remnants only a few millimeters across may be missed. LNPB does not monitor a print for failures.

Every new setup starts in observe mode. A matching image still needs physical confirmation until the owner approves the supervised trials for that exact calibration. Transparent, hidden or visually indistinguishable parts can escape detection. See the [software evidence and acceptance criteria](docs/regions.md).

## Install on an approved pilot host

Use the printer services’ non-root Linux account, a working virtual SD installation, a local Moonraker socket, Git and Python 3.9+ with venv and package access. The usual layout is one `~/*_data` instance and a Moonraker checkout at `~/moonraker`. Finish or cancel jobs, pause the queue and inspect the machine first. Installation restarts services.

```sh
git clone https://github.com/khisanthax/leave-no-print-behind.git ~/leave-no-print-behind && python3 ~/leave-no-print-behind/scripts/manage.py install
```

The installer discovers Klipper, creates a private Python environment, backs up edited configs, registers the guard, setup page and Update Manager, restarts running services and checks readiness. If activation fails, it attempts automatic rollback and verifies recovery. Existing configurations, nonstandard paths, offline staging and rollback are covered in the [operator guide](docs/operations.md).

## Set up once

Open the **Setup** link printed by the installer. You can reopen `/server/lnpb/setup` at your Mainsail address. The page uses your existing Moonraker cameras. Leave timing on Automatic. Smooth plates can use the surrounding structure. A working preview alone cannot prove that a camera supplies fresh images. See [tested camera support](docs/acquisition.md) and the [fixed-camera development plan](docs/fixed-views.md).

1. Choose the cameras that **together** see the entire printable area and the toolhead.
2. With the bed empty and the printer still in its usual resting arrangement, choose **Use current position**. No homing is needed.
3. Tap the corners in the same physical order for each view, starting at the back left. For a partial view, choose its rectangle on the plate map first. Mark any cells hidden by the head or frame. Include the far edge and any purge area.
4. Check the dashed line around the printer. If it includes a busy background or misses the head or gantry, use **Adjust inspection region**. Otherwise leave the automatic outline alone. The plate is always checked.
5. Review combined coverage. Check the real plate and select **Plate is empty — Capture references**. For another usual resting position, choose **Add another resting position** and check the suggested maps on the fresh photos. Edit only what changed. An unseen area in any position keeps the profile in observe mode.
6. Complete the [supervised physical pilot](docs/pilot.md). Once the owner approves the results, record the decision under **Supervised qualification**. Any new capture returns the profile to observe mode.

**Upgrading from an earlier build?** Review the [upgrade instructions](docs/operations.md#upgrading-saved-views). Earlier full-frame approval does not cover a newly selected region. Use **Update a saved position** to correct one of several views. **Recalibrate** replaces the full set.

## When a print is held

Remove the obstruction and choose **Bed cleared — Resume print**. LNPB takes new images and starts that same file once a commissioned inspection passes. Closing the warning leaves the print held. Native Resume also runs a new check.

| Control | What it does |
| --- | --- |
| Recheck | Retries an inspection after a position or camera issue is resolved. |
| More options | Shows the detailed reason, cancellation and a one-job physical override. Inspect the entire plate before confirming the named file within 30 seconds. |
| Keep held | Withdraws the current confirmation or pending check. |
| Native Cancel | Drops the held request without calling a park macro. |
| `LNPB_STATUS` | Reopens a dismissed warning and prints the job ID. |

The native UI can briefly show **Paused** during inspection. A matching scene can start silently after an idle timeout, motor disable or reboot. Unrecognized views stay held. LNPB never moves, homes, heats or probes to establish a view. The admitted file can run its normal startup sequence. See [position recovery](docs/operations.md).

Normal mid-print pause, resume, cancellation and end routines continue on an admitted file. The guard protects Mainsail starts, Moonraker file starts and uploads, OctoPrint-compatible slicer uploads/select-and-print, job queues and `M23`/`M24`. Prep macros belong **inside the saved file**. A host that streams separate G-code lines provides no file-request boundary. Configure such a slicer to upload and print through Moonraker. [Admission contract and upstream sources](docs/architecture.md)

For camera clocks, plate changes, optional finished photos, Update Manager, rollback, uninstallation and fault recovery, use the [operator guide](docs/operations.md). To reproduce the software tests, use the [lab instructions](docs/testing.md).
