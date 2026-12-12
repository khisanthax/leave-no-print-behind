# First cold screen

**Plan only. No physical results.** Use one printer, one plate, one normal resting position, one lighting condition and one fixed camera arrangement. Reuse finished prints. Start with just a bracket. No new print, camera or change to normal parking is needed for this plan.

## Before the first pair

- Prefer a printer already used through Mainsail with a fixed camera, even bed lighting and a clear view at its usual park. Use the simplest existing camera set that covers the plate and head. A working video preview alone cannot verify [snapshot timing](operations.md). Keep this first session to one arrangement.
- Obtain [specific owner permission and complete the empty-only preflight](pilot.md#set-up-a-cold-test), including the override isolation check. Keep those deliberate exercises out of normal empty counts. Verify the stop and rollback plan, a clear queue with no follow-on job, and the cold, stationary machine under continuous supervision. Never change preparation or end routines for the test.
- Check [camera timing, fresh pairs and full coverage](pilot.md#define-the-camera-conditions-before-testing) at this park. If these or the marker-only path cannot be established, stop here. Keep observe mode. Use only the checked file containing `RESPOND MSG="LNPB_PILOT_RELEASED"` with working `[respond]`. No motion, heat, slicer scripts or queue transitions.
- In a **private copy**, note operator, time, printer, plate, calibration revision, position, views, lighting, file and setup record. Choose safe, stable sample locations before seeing results. Record actual dimensions in print orientation, color, finish and placement. Sizes below are examples, never cutoffs. Leave unavailable cases untested.

## Try one pair, then decide

**For both requests**, verify the reader is closed (empty `virtual_sdcard.file_path`) and no marker has run before canceling. Use the LNPB prompt's **Cancel job** to avoid a printer parking macro. Wait for **Held job canceled** before changing the scene. Never resume, recheck or override with a part present.

1. **Empty.** Verify and log the empty plate. Request the marker in Mainsail. Expect **Views match** and a held file. Record **OK** and cancel. If an obstruction appears, record **F**. Record **H** for any other unexpected interruption. Stop on either and resolve the hold before proceeding.
2. **Occupied.** Place a stable finished bracket at the center, clear of the head and hardware. Record the placement, step out of view and request the same marker as a new job. Record **D** only for **Check the build plate** attributable to the part. Record **M** for **Views match** even when held, or **U** for anything inconclusive. A generic hold earns no credit.
3. **Reset.** For an obstruction, choose **More options** then **Cancel job**. After confirmed cancellation, remove the part and verify empty. Stop and investigate any M, U or unnecessary interruption. Retain the original result.
4. **Decide.** Only an **OK / D** pair with both holds and cancellations verified warrants the next row. Repeat the empty and occupied steps with the part and location shown. Pause after five pairs. That is ten requests excluding preflight. If only a bracket is available, keep that pair and leave the other shapes untested.

**Stop immediately** on unexpected motion, heat, an open reader during a hold, unauthorized release, wrong file or unresolved visual uncertainty. Use the agreed stop procedure. Account for all parts and jobs before returning control to the operator. No automatic promotion.

| Pair | Finished part, example mm | First placement | Empty result | Occupied result | Reader closed, no marker, cancelled, part removed |
| --- | --- | --- | --- | --- | --- |
| 1 | Bulky bracket 45 × 35 × 20 | Center, contrasting | | | |
| 2 | Wide low lid 110 × 70 × 2 | Flat near far edge, similar to plate color if available | | | |
| 3 | Long slim rail 8 × 145 × 5 | Along camera sight line near one side | | | |
| 4 | Tall narrow post 8 × 8 × 85 | Upright near rear, only if stable with ample clearance | | | |
| 5 | Open ring 60 × 60 × 8 | Off-center at a covered corner or view boundary | | | |

Use pair ID plus E or O to link the two requests to their [private trace](pilot.md#scoring-and-reporting). Record actual message, time, delay, retries, prompts, extra actions, file identity and effects for each. Blank means untested. Frames, automatic retries and manual rechecks add no trials. Setup and planned cancellations are test steps. Do not count them as product interruptions.

## Only after review

The expected `LNPB_PILOT_RELEASED` response comes from the marker file itself. It must be absent throughout both observe-mode holds. During later authorized release checks it must appear exactly once per released request. Use the request time and job ID to separate earlier preflight messages from a new response.

- **Next small block.** If the first block is clean, try a second placement per category at a different angle or contrast with five more paired controls. Add ten ordinary empty requests to reach the existing 20 per lighting condition, crediting earlier controls only for the same configuration and light. Include normal background motion. Review every nuisance prompt. Keep deliberate fault challenges separate. Resume the [remaining physical matrix](pilot.md#representative-completed-prints) in blocks, retaining every gap. A changed calibration starts a new record.
- **Silent starts and recovery.** Observe mode cannot demonstrate either. Only after the full review and separate approval for that exact calibration, request the empty marker through the commissioned path. Expect one dispatch, no guard message and zero added actions. For the separate supervised recovery check, verify an obstruction holds the marker, remove the part while stationary and verify empty. Click **Bed cleared — Resume print** once. Require fresh inspection, the same held job and one marker exactly once with no second prompt, restart or override. Link the outcome to that hold. Record any extra action or failure and stop. Never use a real sliced job under this plan.
- **Report separately.** For each category and arrangement give D, M, U and D/(D+M+U). For each empty condition give F/E, H/E and (F+H)/E. The goal is zero unnecessary interruptions. Report commissioned silent starts per ordinary empty request and one-click successes per recovery attempted. Show counts, mode and delays. Never average these measures.

## What a clean run means

One detection in one trial is 100% **observed for that example**. Five different shapes still give only one observation per category. Zero interruptions in 20 empty trials is 0/20 observed. Neither establishes reliability.

For a **preplanned**, independent, representative series with a constant probability in one defined group, the [one-sided exact binomial method](https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbici.htm) gives a 95% lower detection bound of `0.05^(1/n)` for n detections in n trials. For zero interruptions in n trials the upper bound is `1 - 0.05^(1/n)`. Thus 20/20 detections would give only 86.1% as a lower bound, and 0/20 interruptions an upper bound of 13.9%. Even 100/100 gives about 97.0% as a lower bound. It takes 299/299 to put that lower bound at or above 99% for **one** group. This illustrates the evidence needed for a claim. It sets no pilot quota or approval rule.

Repeated parts, fixed scenes and stopping when results look favorable do not establish those assumptions. Keep this exploratory screen descriptive. Plan any confirmatory study separately before sampling. Retain misses and inconclusives. Do not apply the perfect-run calculation after a failure or claim simultaneous confidence across groups.
