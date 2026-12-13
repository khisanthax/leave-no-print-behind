# Can a completion photo identify a print left behind?

2026-12-13 · Offline study against [f69008e](https://github.com/khisanthax/leave-no-print-behind/commit/f69008e) · [Prototype](../tests/completion.py) · [Paired trials](../tests/completion_trials.py) · [Regression tests](../tests/test_completion.py)

**Recommendation for the owner — keep the photograph passive.** The same outline can come from a print, a reflection or a shadow. Its disappearance can mean the print moved. Neither observation justifies overriding a fresh inspection. No admission, setup or capture code changed. No new services, camera requests, dependencies or routine actions.

**Evidence update · 2026-12-13.** The [real-camera audit](real-evidence.md) supersedes this study for detector selection. It corrects a job overlap below. Preserve the simulated comparisons for regression only.

## 1. What the existing photo actually contains

[Klipper gate](../lnpb/gate.py) · [Worker](../lnpb/worker.py) · [Operator guide](operations.md)

- `capture_completed` defaults to false. After a released file finishes successfully, the gate can quietly request a photo. It checks for the native reader to finish at half-second intervals, then allows up to three seconds of retries at quarter-second intervals for settling. A new request has priority. The existing explicit completion command also produces a sheet.
- Each camera supplies two images about 350 ms apart plus acquisition time. Source, dimensions and advancing clocks are checked. The worker keeps **only the second thumbnail**, up to 720 × 480 with aspect ratio preserved. It stacks views vertically in sorted camera order, left aligned, and writes one quality-92 JPEG. A mocked two-view capture at 1280 × 720 and 640 × 480 reproduced a 720 × 885 sheet byte for byte and left the reference unchanged.
- The gate rechecks expiry, pose and profile configuration before replacing the profile's last JPEG. A skipped or failed capture can leave the previous file behind. Completion never runs the full empty-reference comparison. The JPEG lacks the first frame, a job identifier, calibration revision, sensor times, park identity and a binding to source identities and panel layout. File age cannot prove which job or arrangement is depicted. A legitimately old completion may still belong to the immediately preceding job.
- A **bare JPEG always abstains** in the experiment. A test fixture supplies known job, profile, revision, position, ordered names, source sizes, a trusted flag and expected byte digest to study optical potential. These are assumptions. A digest checks bytes and cannot attest to content, exposure or which job produced it. A real implementation would have to establish context independently, including changed source identities under the same names. No metadata is written by this study.

## 2. Comparison and scoring

1. A is an empty calibration. C is a fresh pair, as in the existing product. Call `worker.check_view` once per comparison on the original A and C and retain its exact per-view outcome. This includes the existing plate and scene checks. Freshness is a fixture input. The experiment has no job-release path, timing proof, multi-view qualification or preflight retry.
2. Consider B only for a match or a localized change. Verify fixture context and layout, decode the appropriate thumbnail and project it with the existing plate outline. Abstain on unusable quality or clipped cells. A missing, untrusted, mismatched or unreadable photo leaves A/C unchanged. Other baseline vetoes are retained without consulting B.
3. Estimate likely object features using signed RGB differences at two smoothing radii, 2 and 10 pixels, on the rectified plate. Look for changes stronger than the noise floor in neighboring 8 × 8 patches. Discount contrast already present near the same location in A. Abstain on diffuse evidence or when most energy sits in the crop boundary. The full original A/C comparison is untouched. This heuristic has no semantic knowledge of a print and cannot track a part outside the plate crop.
4. Compare B against **both** C images at these coordinates. With b = filtered B−A and c = filtered C−A, measure the projection of c on b, relative signal strength and normalized distance ‖b−c‖/‖b‖. Require consistent votes. `supported` means a similar residual persists. `returned` means only that the selected pixels look more like A. `uncertain` and `unavailable` add nothing. [Source](../tests/completion.py) gives the exact experimental cutoffs. No pose search, online learning or thresholds in production were changed.
5. For the hypothetical additive score, only a baseline match with support changes outcome. A/C retains veto power even when the earlier outline disappears. Separately count what a hypothetical rule that cancelled localized holds on `returned` would do. That rule exists only as a diagnostic count. Neither score is sent to the printer.

Count an occupied match as a miss. Credit a localized result or extra signal only when the paired empty control passes. Otherwise keep the trial in its category as inconclusive. An empty localized result is a false alarm. Report quality, coverage and stability interruptions separately. A/C and the experiment share the same decoded inputs, calibration, noise realizations and controls. A lighting condition has one empty C reused with five different B histories. These conditional scores do not create five independent empty beds.

## 3. Paired synthetic experiment

The [first prototype](https://github.com/khisanthax/leave-no-print-behind/commit/49d04e8) showed three additional signals in the first 12 development conditions on seed 31. A fuller seed 46 recovered only one faint high-view panel. These sets informed the review. After the independent tab failure, the revised matcher required stronger change than nearby A detail and rejected boundary-dominated templates. A rerun on the identical seed 46 preserved every A/C outcome, the single extra panel and all six empty alarms. The revised matcher was then frozen for seed 73. This changes scene, noise, part appearance and placement in the same renderer. It is a new draw from a familiar model.

Each camera has 15 conditions times five substantial forms. Synthetic sizes from the [lighting model](../tests/illumination.py) include height and projected side faces. Bright, dark, colored, translucent, clear and near-matched surfaces rotate among conditions. Both start with calibrated empty pairs. B and the two C frames have independent sensor noise and camera JPEG compression. B also passes through the existing sheet encoder. The original images are 496 × 376 so this trial exercises recompression but little of the real thumbnail information loss.

### Reserved seed 73

[All 150 paired rows](completion-results.csv). Columns ending in AC and ABC are baseline and hypothetical outcomes. The B column is a diagnostic vote for the same C. Each rate below has **15 trials**. The sharp shadow, narrow reflection and shared shadow spoiled three empty controls per view, leaving three inconclusive trials per row under either method.

| Camera and part | A/C detected | With B detected | Misses A/C → with B | Inconclusive each |
| --- | --- | --- | --- | --- |
| Oblique matte · bulky | 12 (80%) | 12 (80%) | 0 → 0 | 3 |
| Oblique matte · tall post | 11 (73.3%) | 11 (73.3%) | 1 → 1 | 3 |
| Oblique matte · low panel | 12 (80%) | 12 (80%) | 0 → 0 | 3 |
| Oblique matte · rail | 12 (80%) | 12 (80%) | 0 → 0 | 3 |
| Oblique matte · open bracket | 12 (80%) | 12 (80%) | 0 → 0 | 3 |
| High textured · bulky | 11 (73.3%) | 11 (73.3%) | 1 → 1 | 3 |
| High textured · tall post | 11 (73.3%) | 12 (80%) | 1 → 0 | 3 |
| High textured · low panel | 11 (73.3%) | 12 (80%) | 1 → 0 | 3 |
| High textured · rail | 12 (80%) | 12 (80%) | 0 → 0 | 3 |
| High textured · open bracket | 11 (73.3%) | 11 (73.3%) | 1 → 1 | 3 |

The gains were a partially visible post and a low panel rendered just five intensity levels above the bed. Occlusion here restores one side of the silhouette to bed appearance in C, with no additional simulated hardware. Three other faint objects remained missed. A follow-up rerendered both gains with identical sensor noise and the object individually removed from B, C or both. Each extra signal required the object in both images. This is an attribution check on those two examples. No method earned detection credit for an occupied result under a failed empty control.

### False alarms and possible suppression

- **Both methods** matched 12/15 empty controls per camera. Each had three localized false alarms (20%) and zero additional quality interruptions. Changing B across five histories added zero alarms among 120 passing combinations. This follows from the measured votes. Retaining all existing alarms follows by design.
- Gradual shade, warm light, daylight, different light between B and C, soft glare and outside movement yielded passing controls. A hard shadow, sharp reflection and shared shadow did not. In six of ten shared-shadow removal comparisons the pattern itself looked retained. With an already empty B, all ten additional votes were uncertain. The original detector still localized the new occupied cases.
- **Unsafe alternative.** Cancelling every localized hold when its earlier outline returned could erase 16 of 30 conditional false alarms. It would also erase **seven valid occupied holds** on the same data, four after movement and three after replacement. Each was paired with a passing empty control. The other 13 moved or replaced parts produced uncertain votes. B could not safely arbitrate the existing false positives.

## 4. Lighting attribution

In a separate sweep on seed 19, a rectangular light reduction of 0, 4, 6, 8, 10, 12, 16 or 24 code values persisted in B and C. For each of two views, repeat with or without a faint post in B and compare both empty and occupied C at fixed noise. The 64 combinations reuse pixels and are diagnostic. Removing the post from B changed **none** of the votes. At 0 and 4 both cameras missed the faint post and passed the empty control. From 6 onward both held the empty bed too. The false pattern received support from 6 in the oblique view and from 8 in the high view. These are stimulus values in one fixture, unsuitable as camera thresholds.

## 5. Independent challenge

A separate AI reviewer used independently rendered images, historical challenges, a local attribution check and an additional sealed alternate-park set after the revision. This is agent QA. The [74-row outcome ledger](completion-qa.csv) records results from those external fixtures. Their generators are outside this repository. The main paired experiment and regression tests below are reproducible from the checkout.

Both methods gave the same decision on **all 74** final observations, including retained parts, removal controls, disturbed pairs and invalid context. The 25 same-position pairs had 12 misses and one inconclusive case. No miss was recovered. Counts below are detected / missed / inconclusive with detection percentage over the entire category. Very small denominators are deliberate challenges.

| QA set | Bulky | Tall post | Broad panel | Rail | Open bracket | Passing empty controls |
| --- | --- | --- | --- | --- | --- | --- |
| Historical | 1/0/0 (100%) | 0/1/0 (0%) | 1/0/0 (100%) | 0/1/0 (0%) | 0/1/0 (0%) | 5/5 |
| New before revision, rerun | 2/1/0 (67%) | 1/1/0 (50%) | 1/2/0 (33%) | 1/1/0 (50%) | 1/0/1 (50%) | 11/12 |
| Alternate park, reserved | 0/1/0 (0%) | 1/2/0 (33%) | 1/0/0 (100%) | 1/0/0 (100%) | 1/1/0 (50%) | 8/8 |

The first prototype falsely supported an empty bed after a change in tab brightness. None of its 1,198 selected pixels lay within 12 rectified pixels of the part. Removing only the part from B left the vote intact. Removing only the light change reversed it. Historical retained examples also concentrated evidence on the crop edge and markings. The revision turned the tab result and all ten historical B votes into abstentions. Across six separate lighting removals, five now matched and the hard window shadow still held. That shadow also spoiled the paired open-bracket control above. The alternate park missed a clear and a faint post, a clear bracket and a faint block.

Other challenges showed why local return cannot cancel A/C. A moved block and a replacement post elsewhere both had a returned outline and localized A/C change. A faint bracket elsewhere passed A/C and also looked returned. A changed gantry and a different hardware pose kept scene holds. An unrelated outside change matched. Wrong B position abstained on the independently calibrated park. Missing or mismatched context, stale C, identical frames and movement between C frames preserved their original outcomes.

## 6. Private fixed-camera replay

No live acquisition. Reused the [three previously staged placements](lighting.md), two open shapes and one bulky object. The replay built simulated contact sheets from the second occupied photograph per view. C for retention used the third and fourth frames of the same burst. A was calibrated from a stable **post-removal** pair. This reverses the usual A/B chronology. Separate images from the empty sequence and a later empty set provided removal controls. These are optical checks under an assumed binding. They cannot verify a true end-of-job sequence, exposure age, or independence between B and retained C.

| Arrangement | A/C occupied localization | Revised B on occupied C | Later empty control for each view |
| --- | --- | --- | --- |
| One view | 1/1 | 1 supported | 1 match |
| Three views | 3/3 | 2 uncertain, 1 unavailable | 2 matches, 1 coverage gap |
| Two views | 2/2 | 1 supported, 1 uncertain | 2 matches |

A/C already localized each placement. Five views had passing later controls. The remaining view had clipped coverage and is inconclusive in isolation. There were no new detections or prevented interruptions. The stricter template test cut support from five views to two. The immediate empty comparison had four matches, one coverage gap and one disturbed pair. Both historical wall-shadow pairs matched. A further late check produced three matches, one coverage gap, one disturbed pair and one localized hold with a returned outline. **Correction** — job history places the disturbed and localized pairs inside an active job. Exclude both from empty counts. Earlier-reference stress comparisons across 24 pairs originally labeled empty produced ten matches, six localized alarms, four scene holds and four coverage gaps, all unchanged. These intervals reuse scenes and some precede B. They are diagnostic comparisons only.

The views belong to three placements, with incomplete maps and four untimed sources. Even a visible outline in all images cannot qualify the cameras or establish a 99% physical detection rate. No camera image, name, address or private capture record is in this study.

## 7. Processing and resource use

Two sequential paired runs on the development host each timed 20 inspections of one oblique view, seed 31. Four C scenes repeated five times gave ten empty matches and ten localized results per run. The B image is fixed across the workload. This is a cost test, independent of the detection scores. Each call timed the original checker inside the wrapper. B-only overhead includes the digest, sheet decode, projection, quality and comparison. The baseline images and JPEG bytes are in memory. Acquisition, filesystem latency, worker startup, job checks and device scheduling are excluded.

| Stage | Wall median, ms | Wall p95, ms | CPU median, ms | CPU p95, ms |
| --- | --- | --- | --- | --- |
| A/C | 215.0–221.9 | 444.2–449.2 | 219.6–223.3 | 446.9–448.9 |
| Additional B analysis | 31.5–33.3 | 38.1–40.5 | 33.2–33.7 | 38.1–44.0 |
| Combined | 251.1–253.7 | 477.1–485.6 | 256.1–261.3 | 479.8–489.3 |

Each range spans the two runs. Compute the extra time per call before taking percentiles. Separate-process median wall times varied from 224 to 354 ms for A/C and 253 to 289 ms for ABC, so subtracting those independent medians would be misleading.

- Replaying just B after the baseline returned peaked at 3,646–3,647 KiB of traced allocations. Separate process runs peaked at 17,576–17,577 KiB traced for A/C and 17,578–17,579 KiB combined. The larger existing A/C peak dominated. Tracing does not cover every native allocation.
- Whole-process peak RSS was 81,332–81,588 KiB baseline and 81,344–81,940 KiB combined, including fixture creation. This variation cannot establish a small net RSS change.
- The single-view synthetic sheet used 32,686 bytes. Re-encoded private sheets ranged from 59,127 to 266,554 bytes. Larger sheets require full JPEG decode, repeated per view in this prototype. The measurements establish no deadline margin on a printer host. No persistent service or storage was added.

## 8. Reproduce and decide

Use the repository's existing [lab dependencies](testing.md). The trial renderer and verification runs used Python 3.12.3, Pillow 12.3.0 and NumPy 2.5.5 on Linux. Keep timing runs serial with a single numerical-library thread. Compare labels directly with the CSV. The exercise needs no cameras or private fixtures.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest tests.test_completion
python -m tests.completion_trials --seed 46
python -m tests.completion_trials --seed 73 --csv
python -m tests.completion_trials --sweep --seed 19
python -m tests.completion_trials --cost baseline
python -m tests.completion_trials --cost both
python -m tests.completion_trials --cost paired
```

All 130 unit tests passed locally, including seven completion tests. The disposable native workflow also passed, including the existing end routine, quiet optional photo, idle capture count, passive settling, cancellation and silent starts after motor disable and reboot. No browser or updater changes or live pilot. The broader regression history remains in [project status](../PROJECT_STATUS.md).

**Acceptance decision.** The engineering experiment preserves every A/C veto. It fails the product case for changing admission. The two additional signals did not transfer to independent challenges or improve the private replay. The tests found no safe reduction in nuisance holds. Absence, incorrect context or an invalid B must always leave A/C in charge. Even a correctly associated photo can show an already removed part, a different park or a misleading shadow. The B heuristic operates on the rectified image and has no proof of object identity, full visibility, unobscured plate cells or tall features above that crop.

**Recommended owner decision.** Keep the current A/C decision, the passive photo option and the existing [camera-only milestone](fixed-views.md) unchanged. No owner action is needed to keep this behavior. If the owner later authorizes a separate evidence study, the useful next data are genuine, ordered A/B/C triplets from naturally completed jobs at the same verified park with comparable empty controls and known retained, relocated and replaced parts. Establish the originating job, image capture validity, exact calibration, pose and camera mapping without user steps or reliance on a file clock. Reserve independent placements and real lighting transitions before evaluating any change. Require an independently repeatable detection benefit with no new empty interruptions, no loss of protection, and measured timing on the intended host. Integration, changes to what is saved and physical trials require separate approval.
