# Controlled physical pilot

The physical pilot is pending as of 2026-12-12. The owner must authorize the specific printer, maintenance window, configuration changes and supervising operator before physical work begins. Keep an operator at the machine during every trial.

## Set up a cold test

1. Record the printer model, kinematics, active plate, firmware revisions, camera models and capture clocks, lighting, host memory, queue settings, and existing end routine. Back up both service configurations. Identify the stop and rollback procedures with the operator.
2. Verify the actual plate is empty and that the printer's existing parking procedure is safe. Establish the pose once under direct supervision. Inspect the guided outline or annotated preview for every camera. In particular, check the far edge of a moving bed and areas near the parked nozzle. Take a separate reference for each physical plate.
3. Verify that setup reports observe mode. Use a marker-only file containing `RESPOND MSG="LNPB_PILOT_RELEASED"` on a printer with `[respond]`. Confirm the file contains no heating, homing, probing or movement commands. Keep slicer start/end scripts out of this file.
4. First exercise native start, recheck, cancel and the two-step override with the plate physically empty. Confirm the file name, camera views, reported motion state, heater targets and first-command marker. A held request must have an empty `virtual_sdcard.file_path`. Verify that an old override cannot release a second copy of the same file.

## Challenge each commissioned profile

Use stationary, removable samples. Put them on the bed only while the printer is idle and its position has already been established. Keep it stationary while a sample is present. Remove and account for every sample before ordinary machine operation.

| Trial | Evidence to collect |
| --- | --- |
| Empty bed across intended lighting | At least 20 inspections per intended lighting condition. Record matches, holds, reason, latency, CPU and memory on the actual host. Include daylight, normal machine light and a moving shadow. |
| Relevant region and background | On an empty stationary machine, check the dashed suggestion on each raw view against the toolhead, gantry and useful printer edges. Include the highest expected Z and any rotated camera. Try moving a harmless marker in the background, then immediately outside and just inside the boundary of a required structure. Record any nuisance hold or missed displacement. Correct only the affected outline where needed. |
| Previous print, thin skirt or brim, and the smallest collision-relevant remnant | Repeat at the center, four corners, near the toolhead and at the far edge. Include matte black, white, plate-matched and transparent material. Record dimensions and the apparent size in pixels for every view. |
| Geometry and registration | With the bed empty, repeat after a normal end routine, motor disable, overnight inactivity and controller restart. Test every approved head position, an unfamiliar one, bed movement and changes in Z projection. Expect a matching visual decision despite unknown coordinates. An unknown arrangement must hold. Check plate changes separately. |
| Combined visibility | Compare the marked map with the physical plate in each resting arrangement. Challenge boundaries between views and areas behind the nozzle. Test the smallest hazard visible to only one camera. Include an object that newly blocks a camera and an ambiguous head silhouette. Record any unseen area and keep unresolved coverage in observe mode. |
| Different resting positions | Repeat the edge and hidden-area sample tests for each saved map. Check that the complementary camera can detect the sample where the other sees the parked head. Test a separately lit head as the plate lighting changes. Confirm a failed edit leaves the earlier reference intact and a successful edit returns the full set to observe mode. |
| Camera failure | Interrupt one of several camera inputs, freeze frames where the camera supports a test feed, introduce a reflection, and interrupt the analysis worker. Confirm the request stays held even if another view looks clear. |
| Entry points and recovery | Use the marker file through Mainsail, the intended slicer and a two-entry queue. Cancel during capture, retry the same name, reconnect the UI and restart during a hold. Check queue order, restored filename, fresh confirmation ID and command trace. |

Record the observed physical truth before recording the software decision. Log every trial, including abstentions, missed samples and failed captures. Suggested columns are time, printer, profile, capture revision, position, view, automatic or adjusted region, lighting, sample, location, observed truth, decision, reason, latency, additional interactions and commanded effects. Keep camera images and printer-specific configuration private.

## Promotion and stop conditions

An occupied bed that reports a match, a clearance after camera/pose uncertainty, an unexpected movement or heat command, or the wrong file starting ends the trial for that profile. Keep it in observe mode. Change the view or lighting, recalibrate, and repeat the full affected matrix. A film or remnant with no distinguishable optical signal needs a physical inspection for each job.

The proposed usability threshold is at least 18 matches in 20 verified-empty inspections per intended lighting condition, alongside zero missed collision-relevant samples and zero pre-clearance actuation. The physical operator defines the smallest hazardous sample for this printer. These pilot thresholds qualify only the tested setup.

After the owner reviews the log and authorizes promotion, record that decision under **Supervised qualification** on the setup sheet for the tested plate. For console-only profiles record the exact capture decision as described in the [operator guide](operations.md). Repeat the marker-only trials under supervision. Exercise a normal sliced job only with a physically verified empty bed. Roll back or return the profile to observe mode on any regression, hardware change or persistent false hold.
