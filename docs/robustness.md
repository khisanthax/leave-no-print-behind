# Fixed-camera lighting and texture audit

December 13, 2026. Baseline [d6ec7ab](https://github.com/khisanthax/leave-no-print-behind/commit/d6ec7ab). This follows the [earlier lighting review](lighting.md) and [fixed camera plan](fixed-views.md). The owner wants an ordinary empty bed to pass silently, while substantial prints and changed hardware still hold the request. No new source, installation, user action or change to parking is part of this work.

## 1. Reproduction and ground truth

Replayed the original full-resolution photographs locally. Checked file hashes and decoded pixel hashes, ran the actual bed projection and scene resize, reconstructed the empty pair mean, measured calibration noise and called the worker comparator. The main six intervals contained 143 recorded pictures out of 144 requests. The missing picture makes one pair unavailable. Never count it as a match. No private picture, configuration, address or capture manifest belongs in this repository.

An image match here means no plate or structural difference. The overhead view **still returns clipped cells** for another view to cover. A per-view match cannot open a job. These are repeated comparisons, not independent trials or measurements of capture age. The owner confirmed removal for the post-removal set. Other clear-looking intervals lack independent contemporaneous ground truth. A mismatch is a potential interruption, even if another camera matches.

| Empty or apparently empty comparison | Baseline matches | Revised matches | Revised residuals |
| --- | ---: | ---: | --- |
| Same session, three disjoint pairs per view | 18/18 | 18/18 | None |
| Earliest reference to first delay | 10/12 | 10/12 | Two plate holds |
| Earliest reference across main transition | 2/12 | 4/12 | Four plate and four structure holds |
| Post-removal reference across main transition | 12/12 | 12/12 | None |
| Later reference to next interval | 12/12 | 12/12 | None |
| Previously reported wall-shadow pair set | 2/2 | 2/2 | Same result against a second reference |

The two recovered comparisons represent **one angle in one transition**. Both still need glare coverage. The three-view arrangement as a whole still holds on the earlier reference. No demonstrated gain in the count of automatic starts follows.

## 2. Every delayed mismatch

The table accounts for all twelve remaining baseline differences. We inspected individual checks even after the first veto. Locations are in image coordinates. Diagnostic correlations used offsets only to investigate likely causes. Production never shifts either image. These tests identify the rejecting signal. The photographs cannot establish the physical cause of every change.

| View and interval | Pairs | Evidence and disposition |
| --- | ---: | --- |
| Three-view timed, first delay | 2 | Grain correlation fell below the stored test in adjacent tiles, alongside a contour and a faint outline. The first frame had seven affected 16-pixel tiles. Offsetting a copy of the normalized texture one pixel improved high-frequency correlation from 0.857 to 0.918. The wider image also had shifted edges. Preserve the holds. |
| Three-view timed, main transition | 2 | Same tests failed. The first frame had 26 affected tiles. The corresponding diagnostic improved from 0.827 to 0.902. Median plate intensity changed by only two codes. Native patches show apparent offsets near one or two pixels and reduced grain. Camera sampling, vibration, compression and actual movement cannot be separated here. |
| Three-view side, main transition | 2 | Individual plate checks passed in the first-frame diagnostic. The paired weak-outline check found coherent residuals in the finish. The wider view also showed a shifting band below the rail. Original wall shade and changes on the projected bed coexist. Masking the wall alone would leave this hold. |
| Three-view overhead, main transition | 2 | Fine grain near a lower corner lost point-sample correspondence and apparent detail. In the first frame, eight tiles failed while the median tile deviation stayed near 9 levels. The same tiles showed high-frequency correlation of about 0.54 to 0.66 after integrating the source area. The additional sampling recovered both comparisons. A change in sampling of the finish is sufficient to explain the original veto. The physical origin of that change is unknown. |
| Single view, main transition | 2 | The plate matched. A dark vertical feature at a rear support shifted roughly four native pixels. Two opposing edges around x=236–238 in the reduced scene and the displacement test fired. This is an actual image displacement. Its mechanical cause cannot be inferred. Keep the hold. |
| Two-view timed, main transition | 2 | The plate matched. Below the rail, one flank of a bright, partly saturated band changed while the rail edge stayed nearly fixed. The trough moved roughly one reduced row, from about 202 to 187 gray levels at a sampled strip. Both displacement tests fired. This is consistent with changing reflected light or shadow. There is too little visible detail to rule out a moved thin structure. Keep the hold. |

The two-view opposite angle matched in both intervals. The first post-removal calibration attempt on the timed two-view angle had a within-pair edge difference in scene block (column 0, row 7). The second complete pair passed. Its cause is uncertain. Keep the normal bounded retry. A supplementary earliest-to-removal cross-check also found fine detail loss in the side and overhead views and a weak plate response in one single-view pair. These reuse the same images and are outside the four delayed sets.

The last audit interval had five matches on unchanged-looking views, six holds with visibly changed geometry and one unavailable pair. The single view showed a head in a different position and a large band across the plate. The two-view arrangement showed a substantially changed plate projection and moving hardware. Three of the six were unstable and three localized. In two other diagnostic intervals the side-view wall shadow still matched twice, while the other ten pairs held against the post-removal reference. Unknown occupancy and simultaneous movement rule out credit as false alarms or detections.

## 3. Alternatives and engineering decision

- A global brightness correction did little for the early comparisons. The typical intensity barely changed on several of them. Translation improved diagnostic correlation but could hide actual movement. Reject alignment, camera votes, cutting the upper region, new reference prompts and blanket threshold changes.
- A single bilinear sample per grid point can skip much of the finish in a dense image. Averaging every view caused new mismatches on the previously passing transition in two lower-resolution angles. Restrict the additional grid to a projected source area divided by its longest edge of at least twice the 256-pixel grid width. Among the six provisional outlines, only the overhead view qualified, about 659 source pixels by that measure.
- For new eligible adaptive calibrations, integrate nine bilinear samples per cell using the original projection and premultiplied source boundary. Preserve the original grid too. The integrated noise estimate cannot exceed the original. Keep original exposure, variation, stability, weak outlines and glare checks. Compare individual-frame contours and texture on the integrated grid. Retain raw grain-loss checks and require corresponding high-frequency texture at the same location to explain apparent sampling loss.
- A broad reflection can produce a curved response in the faint-outline filter. Subtract only the smooth positive luminance component inside a locally brightened, nearly neutral patch. Keep the original threshold, color differences, opposite polarity, individual-frame vetoes and clipping checks. Sharp light boundaries remain ambiguous.
- A thin colored piece of hardware can disappear from the automatic mask at almost unchanged luminance. Test for sustained signed color differences on both sides of a strip inside the inspection envelope. Require a quiet background in at least one image. Follow uninterrupted diagonal support too. Check within the pair and against the saved scene. All previous plate and structure checks remain.

See [projection and structure](../lnpb/vision.py), [calibrated comparisons](../lnpb/compare.py), [local evidence](../lnpb/lighting.py), [worker](../lnpb/worker.py) and [regressions](../tests/test_sampling.py). No lighting classification uses a clock, camera-specific identifier, learned empty image or manually added mask.

## 4. Review and corrections

1. A separate agent supplied a blinded 200-case challenge using the real worker with synthetic camera and queue responses. It reproduced thin colored movement missed by luminance and by the automatic mask. It also reproduced a tip against a shaded wall with only about four to six codes of visible difference. A sharp wall boundary can be indistinguishable from a new solid edge. Keep uncertain cases visible in the results.
2. An early strip detector also fired on color casts at fixed edges in real controls. Requiring agreement against both flanks, a locally uniform background in one frame and sustained support separated the tested cases. A later diagonal example exposed the need to follow a sloped edge instead of counting only one column.
3. The first dense prototype lost five original localized detections under both uncompressed and JPEG rendering. The area samples alone erased the fine finish beneath a plate-colored body, panel, rail, post and open part. Restoring the original tile contrast check recovered the body and panel. Checking fine loss with the corresponding integrated detail recovered the other three. A sliding contrast check also caught narrow parts falling between large tiles.
4. The reviewer replaced grain with different grain of similar brightness. A whole-tile correlation alone missed two narrow substitutions. Requiring positive evidence in every quarter prevented an unchanged neighboring surface from masking a narrow substitution. Pooling different weak cues into one line then reintroduced the actual overhead hold. Each cue now needs independent spatial support.
5. Correcting broad reflections without testing their color caused a new miss on a translucent panel in seed 4. Rejected that candidate. The local channel shifts must agree within five levels before subtracting any highlight component. Added the failed exposure and three more noise realizations to [the translucent panel regression](../tests/test_lighting.py).
6. The old synthetic panels lacked high native sampling density, small changes in grain phase, equal-color replacement of texture, wire-thin movement, or the particular bright wall and rail interaction. Several tests could pass on a disturbance alone. New tests assert the localized reason for occupied fixtures separately from the structural veto and compare directly to the old worker. Treat any fixture used to choose a correction as development data.
7. The operator still has exactly the existing setup and recovery path. No second lighting reference, calibration prompt or extra camera is required. No action changed the live printers. The [upgrade rules](operations.md#upgrading-saved-views) keep old point-sampled archives in use. A new or deliberately recaptured adaptive high-resolution view stores both scales. Software improvements to the lighting model can change its response on existing format 4 views. No archive is rewritten during inspection.

## 5. Occupied controls from actual photographs

- Two open parts and one bulky part had been staged on three printers. Both occupied pairs at all six angles localized against their matched post-removal references. That is 2/2 open and 1/1 bulky at the comparison stage. The timing and coverage checks still preclude a qualified trial. No physically staged post, panel or rail series exists here.
- Post, rail, panel, block and ring each localized in 6/6 overlays at new locations on the saved later images. The panel included independent sensor noise. The overhead case also localized all five against the earliest reference after its texture correction. That repeats the same five overlays. The overhead control still needed complementary glare coverage. These are synthetic insertions on real backgrounds, with no measured physical dimensions.
- Jobs, false alarms on an operating printer, overnight stability, pose repeatability and the 99% physical objective remain unmeasured. Earlier and later images of one part are dependent. Neither an inconclusive control nor a withheld job can be credited as a detection.

## 6. Independent challenge results

The QA agent created separate synthetic scenes outside the checkout. The images were rendered locally, with no network camera. The primary challenge used the worker to calibrate from a simulated service and check pairs against the saved archive. The original two angles selected format 4. High-resolution challenges exercised format 5, including JPEG and projective sampling. The renderer and review were independent of the initial implementation. Results used in correction are now development evidence.

### High-resolution challenges

For each occupied cell below, entries are localized detections divided by total cases. Each had a passing empty control. Every shortfall in these rows was an occupied image match. None was a disturbance or a structural veto. Each row is a separate synthetic challenge. Do not pool these trials into a reliability estimate.

| Panel | Post | Rail | Low panel | Body | Open bracket |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original dense JPEG, two grain levels, baseline | 5/6 | 5/6 | 6/6 | 6/6 | 5/6 |
| Same, revised | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| Changed projection and finishes, lower grain, baseline | 1/4 | 1/4 | 4/4 | 4/4 | 1/4 |
| Same, revised | 3/4 | 3/4 | 4/4 | 4/4 | 3/4 |
| Changed projection and finishes, stronger grain, both | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| Reserved placements and reflection, both | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |

The residual misses were a matte post, beam and open bracket on the lower-contrast finish. The comparator also held a deliberate one-source-pixel grain translation on otherwise similar plates. Ordinary rest, soft shadow, glint, gain and warm lighting controls in the first dense panel improved from 8/10 to 10/10. Keep the two deliberate texture shifts separate. In the second panel all four rest and soft-shadow controls matched. A diagonal colored change that had cleared now held, while the outside patch matched. The reserved challenge included five occupied examples on the reflection. Both empty controls matched.

The agent ran 129 comparisons after the texture correction and checked 29 targeted cases again after limiting highlight compensation to neutral changes. All 29 agreed, including three glint controls, all 15 reserved occupied cases and all three inherited misses. The 129 cases include non-occupancy checks and are not 129 placements. Archive checks also covered mixed positions, targeted replacement, rejection on downgrade and malformed model selections.

### Low and high camera challenge

The 200-case independent set renders the same placements at two angles. Baseline empty matches were 6/12 low matte and 8/12 high grain. The revised worker matched 7/12 and 9/12. Exposure down and up, warm light, side spill, a broad shadow and a broad reflection matched at both angles. A sharp shadow crossing the plate and a narrow reflection held both. Soft and sharp wall shade held the low view only. Mixed lighting held both. These are nuisance interventions on synthetic empty controls.

| Synthetic category | Low matte localized with passing control | High grain localized with passing control |
| --- | ---: | ---: |
| Post | 7/12 | 9/12 |
| Rail | 7/12 | 9/12 |
| Panel | 7/12 | 9/12 |
| Body | 7/12 | 9/12 |
| Open bracket | 7/12 | 9/12 |

All occupied images localized, with five and three inconclusive results per category because of their empty controls. The thin colored wire and mid-pair movement now held. Outside-background controls matched. One isolated simulated tip nearly the same color as the shaded wall still cleared at the higher angle. The difference over the sampled strip was only around four to six intensity levels after resizing. Six high-view belt shifts were outside the inspected region. Keep those separate from in-region movement. A clipped or optically indistinguishable part cannot be recovered by this method.

Both isolated scrap examples localized. They receive no substantial-print credit.

## 7. Operator acceptance

Stay in observe mode. Do not qualify an incomplete map or treat an unknown exposure age as current. All positions, cameras and parking routines stay fixed. A supported, matched start still requires zero actions. Recheck after a genuine obstruction remains one action. This work added no runtime warning or service.

For the [camera-only screen](fixed-views.md#8-development-plan-and-qualification-proposal), use the existing timed angle of the two-view arrangement first. Record the opposite angle separately as untimed evidence. Begin with the same natural park, an owner-confirmed clear bed, a broad low part near the uncertain boundary and a matched removal control. Repeat under ordinary daylight and room lamps, then reserve another interval. Include the band under the rail. Do not move hardware to reproduce it. If stable, challenge the narrow matte post, rail and open bracket before enlarging the sample. Count the empty interruptions even if the object would also have held.

The single view still lacks an acquisition bound and shows a changed support edge in the early images. The three-view arrangement still has two untimed angles, clipped overhead cells, and a timed angle sensitive to apparent texture shifts. The two-view arrangement has a timed feed but incomplete verified coverage and an ambiguous bright band. There is no supported claim of field reliability or release readiness for any arrangement. Live changes, commissioning, a different freshness or coverage policy and actual jobs all remain outside this audit.

## 8. Regression and limits

- Linux unit discovery passed 123 tests. The historical strict benchmark reproduced all 864 decisions. Its 96 optical misses remain documented in [requirements](regions.md#synthetic-results-by-fixture).
- The [JPEG panels](../tests/illumination.py) ran again on the final implementation. Seed 0 matched 23/24 empty controls. The unstable partial-shadow control left 23/24 credited and one inconclusive in each of the five substantial categories. Seed 4 matched 24/24 controls, with 24/24 posts, rails, panels and open parts and 23/24 bulky. One occupied pair was unstable. The previously missed translucent panel over the highlight localized. Neither panel had an occupied match. Both held 24/24 disturbances and matched 4/4 outside-background controls. Scraps localized 3/4 and 4/4 respectively. Median and 95th percentile comparison times were 107/798 ms and 103/830 ms under concurrent load. These measurements exclude acquisition and dispatch.
- The pinned Klipper and Moonraker stacks, workflow, qualification, installer, update and rollback exercises passed during this development cycle. The reliability exercise ultimately passed, including one- and four-camera observation. Five two-camera simulated workers took 2.082 to 2.662 seconds from launch, peaking at 78,772 to 84,908 KiB. This is different from time since exposure.
- Resource contention is a practical risk. Earlier runs reported expired inspections, a late camera decision, a simulated camera read failure and timeouts waiting for observe mode. They occurred at different steps, including during concurrent tests. Expiration also occurred on a browser rerun without concurrent image batches. There is no proof that contention was the sole cause. No deadline was extended. Keep the failures in the operator assessment even when a subsequent run succeeds.
- The final one- and two-camera Mainsail runs passed 31 checks, including 13 silent starts and seven one-click recoveries of the original file. One-time setup remained seven and 19 actions respectively. A dismissed prompt still held the job. The physical interruption rate is unknown. Serial reruns demonstrate successful workflows, not guaranteed latency on a printer host.
