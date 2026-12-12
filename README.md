# Leave No Print Behind

[Current status](PROJECT_STATUS.md) · [Development logbook](LOGBOOK.md) · [Contributor instructions](AGENTS.md)

LNPB holds a requested Klipper file before its first command. It compares fresh views of the parked build plate with a reference for the selected plate. Mainsail shows the filename, the reason for a hold, and controls to recheck or cancel it. A person at the printer can explicitly authorize that one job.

**The release candidate starts in observe mode.** Even a matching image requires physical confirmation. Automatic release is available for a commissioned profile. A faint speck, transparent residue or an object hidden from every camera can escape optical detection. The controlled tests used software printers and synthetic images. See [validation results](docs/validation.md) and the [physical pilot protocol](docs/pilot.md).

## Install on an approved pilot host

Use a Linux Klipper/Moonraker installation with virtual SD printing, a local Moonraker Unix socket and Python 3.9 or newer with venv support. Use the same non-root account as the printer services. The installer also needs Git and package access for Pillow and NumPy, or an existing Python environment with both installed. Budget memory for full-size decoded images. The measured two-camera workload is in the validation report.

1. Finish or cancel existing jobs, pause the Moonraker queue, and physically inspect the printer. Clone the public repository and select the tested candidate. If using the original offline bundle, substitute its local path for the URL.

   ```sh
   git clone https://github.com/khisanthax/leave-no-print-behind.git ~/leave-no-print-behind
   cd ~/leave-no-print-behind
   git switch --detach v0.1.0-rc.1
   python3 scripts/manage.py install
   ```

2. Restart Moonraker and then Klipper from Mainsail while idle. Run the readiness check in the checkout. The pinned tag keeps the original candidate documentation. For managed updates, review the tracking branch and switch back to `main` while idle before enabling Update Manager.

   ```sh
   python3 scripts/manage.py doctor
   ```

3. Run `LNPB_CAMERAS` in the Mainsail console. Edit `lnpb.json` in the config files. Enter the exact camera names and the four bed corners in raw snapshot coordinates. The supplied profiles illustrate overhead and side-angle views. Use `LNPB_PREVIEW` and open `lnpb-preview.jpg` from the config files. Every required camera must see the full usable plate, including its rear edge. The overlay uses the camera's raw image orientation.
4. With the actual plate verified empty, establish a safe pose using the printer's existing, operator-approved routine. Bring the printer to rest, leave the motors enabled, and run these commands. Wait for the console message confirming the reference was saved.

   ```gcode
   LNPB_SAVE_PARK CONFIRM=PARKED
   LNPB_CALIBRATE CONFIRM=EMPTY
   ```

5. Follow the physical pilot protocol before enabling automatic release. For a commissioned profile named `default`, set `automatic_profiles: default` in `lnpb.cfg` and restart Klipper while idle. Other profiles continue in observe mode. On an unhomed printer or a bed parked elsewhere, a new request remains held. LNPB issues no homing, parking, heating or probing command.

The installer defaults to `~/klipper` and `~/printer_data`. Pass `--klipper /path/to/klipper --data /path/to/printer_data` to select an instance. It backs up edited configuration, installs one extra symlink, adds exact includes and creates a dedicated worker environment. Existing `lnpb.cfg` and plate profiles are preserved. A shared Klipper checkout can serve several instances with separate data directories. The installer leaves service restarts to the operator.

## Use a held job

| Mainsail action | Result |
| --- | --- |
| Recheck or native Resume | Captures new evidence for the held file. A clear result releases the file when automatic mode is enabled. |
| Cancel job or native Cancel | Drops the pending request and leaves the printer stationary. |
| Inspect for one-job override | Opens a second confirmation naming the file. Inspect the entire physical plate before confirming. The confirmation expires after 30 seconds. |
| Keep held | Withdraws the current confirmation and discards any in-flight inspection for this request. |
| `LNPB_STATUS` | Shows the profile, held filename, current job ID and reason. Reopens a dismissed prompt. |

Normal mid-print pause, resume, cancellation and end routines continue on an admitted file. The guard protects Mainsail starts, Moonraker file starts and uploads, OctoPrint-compatible slicer uploads/select-and-print, job queues and `M23`/`M24`. Prep macros belong **inside the saved file**. A host that streams separate G-code lines provides no file-request boundary. Configure such a slicer to upload and print through Moonraker. [Admission contract and upstream sources](docs/architecture.md)

For camera clocks, plate changes, optional finished photos, Update Manager, rollback, uninstallation and fault recovery, use the [operator guide](docs/operations.md). To reproduce the software tests, use the [lab instructions](docs/testing.md).
