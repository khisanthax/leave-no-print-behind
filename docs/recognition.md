# Can a completion photograph prove removal?

[Follow-up on geometry, time and references](geometry.md) adds 25 video jobs. Earlier results below retain their original denominators.

**14 December 2026 · Offline feasibility decision · Baseline `6c76508`**

Keep the existing optical comparator and keep the completion image passive. The simplest useful experimental change was a second A/C comparison on a localized alarm. It resolved one historical shadow case. That single case was already known during development. No independent removal sequence replicated the benefit. There is no basis to use this rule to authorize printing.

For identifying a particular object in photographs, the strongest automatic outline came from DINOv2 patch neighbors supplying prompts to MobileSAM. Isolated DINOv2 crops and geometric ORB matches have different strengths. Neither demonstrated reliable clearance. Do not add a model, change the completion sheet, adjust camera positions, or introduce operator work.

[Experimental code and input contract](../research/recognition/README.md) · [Segmentation and retrieval](recognition-matrix.csv) · [All optical configurations](optical.csv) · [Case ledger](paired-ledger.csv) · [Measured costs](recognition-costs.csv)

## Which observations answer which questions?

| Evidence | What it can establish | What it cannot establish |
| --- | --- | --- |
| Three read-only video inventories | 473 MP4 entries, 373 unique completed history matches under the exact basename and 250-second closing-time screen, one previously verified slower render, 99 unresolved under that screen | The entire owner archive, matching physical material or the state after a print |
| 60 additional unique completed jobs, plus 29 previously saved | 463 source-resolution samples across the new jobs. 7,712 encoded frames in the new videos. 51 matching toolpaths with polygons and maximum height. 39 PETG-family and 12 PLA metadata labels. Nine unassigned. | A timelapse end is neither a verified post-completion inspection nor a removal. A slicer color or material field is not a physical observation. |
| 33 chronological historical observations | 11 occupied observations of five placements and 22 empty observations. Three staged placements have immediate removal controls. Two natural jobs lack them. | Repeated frames, camera angles and earlier inspected jobs do not supply independent reliability trials. |
| Supplementary challenges | Seven later empty pairs, one overnight same-object observation and two angles on one other occupied job. Nine additional read-only stills include three contextual views of a paused job, excluded from scoring. | No verified pre-start state or freshness guarantee. The unrelated earlier B for the new job is deliberately a wrong-identity test. |

The named NAS could not be identified through the available name resolution, existing mappings, indexed records or printer archive mounts. The three accessible timelapse roots were local filesystems. The inventory covers those sources. No claim of a complete NAS search. No installation, remote write, motion, job request, configuration change, external image inference or production decision occurred.

### Provenance and validation design

A is a reviewed empty reference pair. B is a prior occupied photograph, sometimes staged, sometimes taken after natural completion. C is a later pair. Both current images must support a recognition call. Only the first has an independent silhouette for overlap. Optical replay assumes timing for analysis. Saved inputs cannot certify live freshness, pose, coverage or approval. In the overnight and different-job challenges the observations are separated in time and do not simulate a qualified burst.

An independent agent audited 170 historical input slots against 90 original image hashes. D29 reuses D02 controls. N01 has the wrong causal order and appears only as a stress record. Natural completion status was reconciled against a later completed record. Some older clock readings were reconstructed. For D09 another view in the reconstructed B sheet followed the first target C by about 10 ms. The selected B panel itself precedes C. The sheet test measures information loss only. No causal whole-sheet claim.

Records preserve camera domain, source job, time interval, original hashes, frame indices and annotations privately. New jobs were split by whole recording and job, without sharing frames or overlapping job intervals on one printer. Sampling used an early image, intermediate progress, a late query and a terminal image plus context. A six-frame case required corrected temporal order. Sequential decoding found three identical constant gray frames. One was unused context. In H02 and H07 the nearest earlier intermediate and the first usable early sample respectively replaced invalid context without changing either scored target. Reran all H comparisons with frozen methods. The first run is superseded. No duplicated gray placeholder was scored. Individual video frames do not establish wall-clock exposure times. Distinct jobs can repeat designs. Two pairs shared toolpath hashes. The cross-split repeat involved an unannotated R context clip outside training.

- **R** contains 25 added development recordings. Ten with independent query and terminal masks trained the local methods. The other 15 are context. Learned segmentation on R uses leave-one-job-out training. Learned R retrieval is withheld because using different fitted models across candidates would leak information.
- **V** contains 23 reserved jobs. One different-camera singleton contributes to segmentation only. Two terminal images are too occluded to label. The remaining 20 support a same-view retrieval pool. Final mask means cover 21 visible terminals. The original V inference used one frozen R model. The later direct patch-prompt variant was evaluated on V only after the first comparison.
- **H** contains 12 additional jobs selected before opening those images. The direct patch-prompt variant was fixed before H scoring. The training forest and patch bank were byte-identical across V and H. The two context substitutions above were made after initial scoring, so H is a corrected confirmation run.
- Separate AI reviewers marked query and terminal silhouettes without model predictions. A second set of polygons had mean agreement of 0.870 across 11 terminal examples and 0.863 across eight historical B images. These are approximate visible-material unions. Holes, contact edges, fused parts and cropped bases have uncertainty. This is independent agent review, without human pixel certification.

## Segmentation and identity

Intersection over union (IoU) is the fraction of the union of two masks that overlaps. Higher is better. All mask means weight jobs equally. Retrieval asks which terminal image in a pool belongs to the earlier query, with the correct job guaranteed to be present. Same camera and related geometry can give away the answer. Wrong matches and abstentions are reported in the matrix. A retrieval success is never counted as an occupied-bed detection.

| Method | V final IoU | H final IoU | H top choice, ORB / DINOv2 | Interpretation |
| --- | ---: | ---: | --- | --- |
| Earlier automatic proposal | .024 | .032 | 9 / 10 of 12 | Hardware and plate movement dominate full-scene differences. |
| Local normalized change | .001 | .006 | 3 / 5 of 12 | A moving plate defeats a fixed early reference. |
| Early, middle and late persistence | .049 | .014 | 8 / 4 of 12 | A growing part and moving machinery both violate persistence. |
| Automatic GrabCut | .063 | .016 | 8 / 5 of 12 | Wrong seeds often select the surrounding hardware. |
| Automatic MobileSAM from change boxes | .052 | .016 | 7 / 2 of 12 | Segmentation follows an incorrect prompt. |
| Approximate G-code volume | .075 | .052 | 9 / 9 of 11 | Heights and an estimated plate projection lack a bound camera pose. V includes 18 labeled terminals with polygons. |
| Polygon intersected with change | .086 | .061 | 9 / 9 of 11 | Slight localization gain. Pools differ where toolpaths are missing. |
| Local random forest | .140 | .307 | 11 / 10 of 12 | Color, position and texture generalize unevenly. |
| DINOv2 patch neighbors | .410 | .445 | 10 / 11 of 12 | Useful coarse foreground without a manual prompt. |
| Forest plus neighbors plus MobileSAM | .432 | .668 | 10 / 11 of 12 | Better outline, variable identity. |
| Neighbors directly prompting MobileSAM | .606 post hoc | **.704** | 9 / 10 of 12 | Best automatic outline in H. ORB projected IoU with wrong matches scored zero was .528. |
| Reviewed box plus GrabCut | .606 | .534 | 5 / 6 of 12 | Useful experimental contrast. Requires privileged localization. |
| Reviewed box plus MobileSAM | .866 | .863 | 11 / 12 of 12 | Large gain from knowing where to look. |
| Reviewed masks, both images | supplied | supplied | 11 / 12 of 12 | Isolated DINOv2 ranked the right job first on 20/20 V and 12/12 H. A closed pool has no absent-object option. |

Whole-frame native ORB retrieved 19/20 V jobs with projected IoU .021. With reviewed masks it retrieved 18/20 and projected IoU rose to .721. This directly demonstrates the background confound. Across H, the two corresponding overlaps were .017 and .700. Earlier natural SIFT results were similarly misleading. All 208 first-image match sites on three repeated occupied observations lay outside the prior silhouette even with a three-pixel allowance. A prior CLIP crop could include the object while the associated mask contained no object pixels. These are spatial audits, without claims about internal neural attention.

In the matrix, pool_n counts queries across eligible same-camera pools. Development used pools of three and seven. Each reserved retrieval comparison used a single view. The matrix includes a coarse patch-change map, change plus semantic voting, reduced-size ORB and combined cosine plus geometric votes. Some combinations recover identities, without consistent gains in localization or removal. ORB checks distinct sites, similarity transforms and residual intersection. DINOv2 uses original-perspective isolated regions before network resizing. Patch search evaluates the whole queried scene against the reference. A small, occluded or matching-color object can be absent from the proposed mask before recognition starts. Even good masks leave ambiguity when objects repeat or lighting changes.

## Actual removal and interruption results

Each cell counts **observations**. P means an obstruction signal, E a positive empty match, U inconclusive. The screen preserves reference gaps and original quality failures as U. A U on an empty bed is still an interruption. Occupied E is a miss. A P can arise from the wrong pixels. The raw replay produced 11 occupied positives and ten empty alarms before quality screening. The CSV includes raw and screened counterfactuals in both directions for 113 configurations. It excludes N01 from counts.

| Screened method on the same original observations | Occupied P / E / U | Empty P / E / U | Empty interruptions |
| --- | --- | --- | ---: |
| Existing comparator | 10 / 0 / 1 | 6 / 9 / 7 | 13 of 22 |
| Standalone positive surface comparison | 10 / 0 / 1 | 0 / 3 / 19 | 19 of 22 |
| Local mask with ORB | 10 / 0 / 1 | 0 / 3 / 19 | 19 of 22 |
| Direct neural prompt with ORB, alone or fused with surface | 10 / 0 / 1 | 0 / 3 / 19 | 19 of 22 |
| Reviewed B with isolated DINOv2 | 3 / 0 / 8 | 0 / 3 / 19 | 19 of 22 |
| Conditional A/C recheck on an alarm | 10 / 0 / 1 | 5 / 10 / 7 | **12 of 22** |

The conditional rule only changes D28. The five lighting and wall-shadow controls went from one alarm, three matches and one U to four matches and one U. The standalone comparator made two matches and three U. On the seven extra empty controls the conditional and existing comparators both gave three matches and four U. All three additional occupied views localized under both. Recognition alone using the direct neural prompt abstained on all three. Fusion found the two unrelated-job views through A/C. That is useful obstruction evidence and gives no credit to B identity. The overnight monochrome view defeated the new standalone approach. The other-job challenge also fooled isolated patch similarity. Disappearance of a template cannot establish removal.

The three staged placements were two open forms and one bulky part. H1 and N1 were open natural prints. N1 contributes four original occupied observations and an overnight repeat. The extra multipart placement contributes two views and no matched removal control. Tall, narrow, long, shallow, multipart, low-contrast, bright, shaded and cut-off examples extend the visibility study. There are no corresponding independent detection rates by shape or color under qualified conditions. No verified moved or rotated completed part, partial removal, exact color match, new qualified parked pose or genuine pre-start sequence with all controls was found. **No 99% reliability inference is supported.**

### Why the disputed cases differ

| Cases | Photographic diagnosis | Consequence |
| --- | --- | --- |
| D02, D03 | Weak right-boundary and illumination change. Earlier proposed C pixels did not intersect the marked part. Feature votes landed on stationary surroundings. A narrow off-plate edge still differed. | Surface appearance returned. Insufficient support for automatically dismissing the residual. |
| D05, D06 | A shifted wall shadow and changed light beside the head overlap part of the old silhouette. Earlier residuals missed the mapped surface altogether. | An earlier empty-zone loop succeeded without testing any local region. Requiring nonempty support and accounting for off-plate changes leaves uncertainty. |
| D10 | Low-angle glare, altered texture and hotspot near the former part. Only about 43% of expected interior edge evidence returned. | No defensible empty reversal. |
| D24, D25 | Production matched both empty images. A rear cable and column supplied misleading matches in the older experimental pipeline. | These were experimental false positives. Requiring positive structural return risks additional interruptions. |
| D28 | Wall illumination changed. Both C views restored the plate, markings and boundary without a connected residual under the experimental screen. | Only supported development reversal. A known case cannot validate a new policy. |

The experiments compare signed local luminance, chromatic changes, new edges, returning marks, a grid of weak regions, the plate rim, above-plate components and pair stability. A separate local edge and correlation check around off-plate changes recovered no additional screened empty match. Empty intersections, missing marks and inconsistent pairs cannot stand in for returned surface. Neither the entire wall nor the whole region above the plate can safely be treated as a print.

### Compression and cost

On eight unique B images, mean local proposal IoU was .598 native and .599 with the reconstructed sheet. MobileSAM with change prompts reached .731 native. Direct semantic prompting reached .743. On the 11 original occupied observations, the mean ORB alignment to the first reviewed C contour rose from .394 with the previous masks to .488 with local masks, .737 with direct semantic prompts and .876 with reviewed masks. Reviewed-mask sheet alignment was .873. Median supporting ORB sites dropped from 54 to 36 with the sheet. Repetitions, matching poses and privileged masks limit the result. No storage change is justified.

Six real development scenes, two cycles and one excluded first timing supplied eleven warm samples per microbenchmark. The same workstation ran each path separately. Native ORB extraction on two images plus fitting took a median 107 ms. Local segmentation took 42 ms. GrabCut refinement alone took 216 ms. The learned ensemble, MobileSAM and isolated encoding took 1,160 ms on CPU (p95 1,363 ms) or 501 ms with DirectML (p95 625 ms). The latter still uses a CPU decoder. Mean process CPU was 2.67 and 1.55 cores respectively, with peak working sets of 661 and 622 MiB. Average device-wide GPU use was 8.6% during the accelerated run, peak 38%, with 5,366 MiB peak device-wide allocation. These readings include other graphics workloads. Neither allocation nor utilization is process-exclusive. A separate surface replay measured 61 ms median per pair. Operations in the cost table can be nested. Do not add them as independent end-to-end timings.

Three model files total 133,113,540 bytes. The local fitted forest and bank add 11,191,694 bytes. The isolated research environment including tooling occupied about 559 MB. No printer-host timing estimate follows from these numbers.

## Ranked decision

1. Keep current behavior. The smallest promising follow-up is a strictly conditional positive A/C recheck. Require independent empty and occupied evidence before proposing any admission change. D28 alone is insufficient.
2. For offline object localization, use DINOv2 patch neighbors with optional MobileSAM refinement. ORB supplies inspectable geometry. DINOv2 crops work well with good isolation in a closed pool. The cost and unreliable rejection of absent objects prevent a production recommendation.
3. Keep G-code optional. Its coarse extent can propose a search area. Its unbound projection, missing files and lack of true bed-state evidence rule out a clearance decision. A mandatory annotation, setup step or model would violate the product objective.

The limiting evidence is the lack of independent, matched before-start and removal sequences. Additional unpaired timelapses cannot fill it. A production change, changed storage, live pilot, promotion or release requires a separate owner decision.
