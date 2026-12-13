# Controlled physical pilot

**Pending as of 2026-12-13.** The goal is at least **99% detection of substantial completed prints under qualified camera conditions**, with uninterrupted starts on clear beds. Evaluate each substantial category separately. No physical rate has been measured.

The owner must authorize the specific printer, maintenance window, configuration changes and supervising operator before physical work begins. Keep an operator at the machine during every trial.

Start with the [first cold screen and blank scorecard](first-screen.md). After the empty-only setup below, try one empty check and one finished bracket before gathering more samples. Count eligible paired controls toward the existing empty screen. Keep [observed results and reliability claims](first-screen.md#what-a-clean-run-means) separate.

Start with [one existing fixed arrangement](fixed-views.md#8-development-plan-and-qualification-proposal). Keep all cameras and normal parking behavior unchanged. Test locations between mapped cell centers and across shared field boundaries, including a broad low part and a tall post at the same location. This adds no recurring operator action. A pilot job still requires complete qualified coverage and separate approval.

An optional [camera-only study](../LOGBOOK.md#occupied-camera-review) can precede the pilot. With permission, save two pairs per view of a stationary finished print before removal. Once the operator confirms the bed is empty, save a reference pair and a separate empty control pair at the same park, lighting and camera geometry. Keep the originals private. Treat paused or in-progress prints as visibility examples only. Evaluate timing, image quality and repeatability before attributing an obstruction to the part. This study requires no job request and cannot establish silent starts or recovery.

## Set up a cold test

1. Record the printer model, kinematics, active plate, firmware revisions, camera models and capture clocks, lighting, host memory, queue settings, and existing end routine. Back up both service configurations. Identify the stop and rollback procedures with the operator.
2. Verify the actual plate is empty and that the printer's existing parking procedure is safe. Establish the pose once under direct supervision. Inspect the guided outline or annotated preview for every camera. In particular, check the far edge of a moving bed and areas near the parked nozzle. Take a separate reference for each physical plate.
3. Verify that setup reports observe mode. Use a marker-only file containing `RESPOND MSG="LNPB_PILOT_RELEASED"` on a printer with `[respond]`. Confirm the file contains no heating, homing, probing or movement commands. Keep slicer start/end scripts out of this file.
4. First exercise native start, recheck, cancel and the two-step override with the plate physically empty. Confirm the file name, camera views, reported motion state, heater targets and first-command marker. A held request must have an empty `virtual_sdcard.file_path`. Verify that an old override cannot release a second copy of the same file.

## Define the camera conditions before testing

Record the exact plate, profile, capture revision, camera angles and resolution, intended light range and each normal resting position. Verify capture timing, fresh image pairs, stable mounts, focus, exposure, empty references, outlines and complementary coverage in that same position. Include the edges, the area near the nozzle and the highest expected park. Use the [qualification guidance](operations.md#visual-arrangements-and-qualification). This establishes the conditions for testing in observe mode. It grants no automatic start authority.

Plan the normal trials and the separate fault challenges in advance. Keep any blind spots, unsupported conditions and untested combinations in the report. Never disqualify a trial after seeing the result because a part was hard to see, a camera failed or the lighting changed within the intended range. Keep results from different calibrations separate.

## Representative completed prints

Score the occupied trials in observe mode. Use removable, finished parts with the printer cold, idle and already stationary in the chosen position. Keep it stationary while occupied. Use only the marker file. Cancel the held request before changing samples between trials. Never override or resume with a sample present. Account for all samples before ordinary operation.

Assign the category before inspection. Measure width × length × height in the as-printed orientation. Scale these examples to fit the printer. They define no size cutoff. A thin panel can be substantial even when its thickness is only two millimeters.

| Category | Example specimens (mm) | Placement and view to challenge | Physical result |
| --- | --- | --- | --- |
| Bulky | 45 × 35 × 20 bracket and 70 × 60 × 40 housing | Center and far corner, overhead and oblique | Untested |
| Tall, narrow | 8 × 8 × 85 post and 12 mm diameter × 110 cylinder | Near the parked head and rear edge, small top face overhead and silhouette from the side | Untested |
| Wide, low | 110 × 70 × 2 panel and 90 × 60 × 6 shallow tray | Front and far edges, low grazing angle and overhead | Untested |
| Long, slim | 8 × 145 × 5 rail and 5 × 100 × 10 rib | Along and across the line of sight, diagonal across two views | Untested |
| Open or irregular | 75 × 60 × 45 arch and 60 × 60 × 8 ring | Corner, camera overlap and partly behind the head in one view | Untested |
| Small remnants, diagnostic only | 3 × 2 × 1 scrap or short filament curl | Optional comparison at center and edge | Untested |

For each substantial category vary orientation, center, edges and all four corners where the part fits. Include boundaries between views and a placement visible to only the complementary camera. Repeat across saved resting positions and intended lighting. Rotate matte black, white, bright colors, plate-matched, translucent and transparent materials across the shapes. Include both high and low contrast for each category. Do not reclassify a transparent finished print as debris.

Use overhead, oblique and low side views where available, including single and complementary camera setups. Record actual angles and the apparent size in each view. If a view is unavailable, mark the gap in the test matrix. These comparisons do not require extra cameras for normal use.

## Empty controls and reliability checks

| Trial | Evidence to collect |
| --- | --- |
| Ordinary clear bed | Pair occupied trials with verified empty checks under the same conditions. Start with [one pair](first-screen.md#try-one-pair-then-decide). After review, build up to 20 empty inspections per intended lighting condition, including eligible earlier controls. Include daylight, machine light, moving shadows and consecutive jobs. Record decisions, interruptions, latency, CPU and memory. |
| Scene boundary | Check the suggested region against the toolhead, gantry and required edges, including high and rotated views. Move a background marker outside the region, then just outside and inside a required structure boundary. Record nuisance holds and missed displacements separately. |
| Rest and registration | With an empty bed, check each approved arrangement after the normal end routine, motor disable, overnight idle and restart. Lost coordinates alone should permit a visual match. Check moving-bed projections, Z changes, independent head lighting and unknown arrangements. An unfamiliar view must hold. Test plate changes separately. |
| Coverage and edits | Check each map independently, including new occlusion and ambiguous head silhouettes. Confirm a failed edit preserves the old reference and a successful edit returns the full set to observe mode. An unresolved gap keeps the profile in observe mode. |
| Fault challenges | Interrupt one camera, use a frozen test feed where supported, introduce glare and interrupt the worker. Trace whether unreliable evidence holds the job even when another view looks clear. Keep deliberate disturbances separate from normal empty-bed trials. |
| Entry points and recovery | With an empty bed, use the marker through Mainsail, the intended slicer and a two-entry queue. Cancel during capture, retry the same name, reconnect and restart during a hold. Check queue order, restored file, fresh confirmation ID and first command. |

## Scoring and reporting

Log physical truth **before** the software decision. Record trial ID, time, test conditions above, mode, region choice, specimen, dimensions, finish, location, orientation, actual decision and reason, retries, delay, prompts, actions, file and commanded effects. Keep images and printer-specific details private.

Count one result per independently placed sample or planned empty request. Use the first automatic inspection outcome after bounded internal retries. Multiple cameras, frames, retries, manual rechecks and overrides add no trials. Link recovery results to the original trial.

### Occupied bed

For each category and camera arrangement, record three mutually exclusive outcomes.

- **D, detected** means the sample caused a visual obstruction result (“Check the build plate”). Use the paired empty control to distinguish an unrelated scene change.
- **M, missed** means the views matched despite the sample. “Views match” in observe mode counts as a miss even though the file stays held.
- **U, inconclusive** covers other outcomes such as a failed capture, a timing fault or an obstruction that cannot be attributed to the sample. A generic hold earns no detection credit.

Report the following row for each tested category, profile and position. Keep the underlying breakdown by lighting, color, angle and placement so a weak view remains visible.

| Category and conditions | Trials N = D + M + U | Detected D/N | Missed M/N | Inconclusive U/N | Comparison with ≥99% |
| --- | --- | --- | --- | --- | --- |
| Enter one row per group | Count | Count and % | Count and % | Count and % | Below, meets observed target, or untested |

Compare the unrounded D/N with 99% for each substantial category. For example, 98 detections in 99 trials fall short even though the percentage rounds to 99%. No trials means untested. Never combine categories into a single accuracy number.

Plan repetitions and placement mix before collecting data. A small perfect series is screening evidence only. State sample counts, diversity and uncertainty before making a reliability claim. Report small remnants separately without a pass threshold. Missing a few-millimeter remnant is acceptable. Leave ordinary sensitivity intact without new checks, warnings or tuning for scraps.

### Verified empty bed

For each setup, mode and lighting condition report **E** ordinary empty requests, **F** false obstruction alarms and **H** other unplanned interruptions, such as a camera outage. Assign each request to at most one interruption class. Report false alarms **F/E** separately from all interruptions **(F + H)/E**. Show counts, delays, prompts and extra actions. An expected observe-mode confirmation after a match is neither a false alarm nor evidence of a silent start.

For commissioned trials, also report silent, successful starts divided by all normal verified-empty requests in that mode. The intended path adds zero warnings or actions. Investigate each avoidable interruption, including background motion. No false-alarm allowance has been approved. Do not trade a quieter empty-bed result against missed prints or accept nuisance holds to catch tiny scraps.

| Setup, mode and lighting | E | False alarms F/E | Other interruptions H | All interruptions (F + H)/E | Silent starts | Delays and extra actions |
| --- | --- | --- | --- | --- | --- | --- |
| Enter one row per group | Count | Count and % | Count | Count and % | Count and % or inapplicable in observe mode | Record per request |

## Stop conditions and owner review

Stop immediately on unexpected motion or heat, an unauthorized release, clearance with unresolved camera or pose uncertainty, or the wrong file starting. Keep or return the profile to observe mode. No pre-clearance actuation is acceptable.

On a missed substantial print, cancel the held request, document the case and investigate the view before considering promotion. Keep the original outcome even if a repeat succeeds. After a change, recalibrate and repeat the affected matrix under a new revision. A missed tiny remnant alone does not stop the pilot or impose a recurring inspection.

Review the category results, empty-bed interruptions, coverage, limitations and command traces with the owner. No score automatically commissions a profile. Only after explicit approval for the exact calibration, record the decision under **Supervised qualification** or use the [console procedure](operations.md#visual-arrangements-and-qualification). Repeat supervised empty marker trials. For a separate marker-only recovery check, remove the detected part from the stationary bed and verify it is empty before using the one-click action. Exercise a normal sliced job only with separate authorization and a verified empty bed. Roll back or return to observe mode on regression, hardware change or persistent false holds.
