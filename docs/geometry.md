# Can job geometry distinguish a retained print from a shadow?

14 December 2026 · Offline study following [the object and surface investigation](recognition.md) at `2e8ff4b`

**Keep the production comparator and passive completion photo unchanged.** A projected outline can find a part that an image model missed. The same approach can land on the toolhead or background. A positive match there says little about whether the bed has been cleared. No candidate demonstrated a safe reduction in interruptions on independently verified, job-linked removals.

[Experiments and data contract](../research/geometry/README.md) · [Method matrix](geometry-matrix.csv) · [Independent confirmation](geometry-confirm.csv) · [Per-job outline scores](geometry-cases.csv) · [Costs](geometry-costs.csv)

## What the evidence supports

The owner prioritized a substantial print retained at its original location or removed. Dedicated relocation and rotation recognition are deferred. A is a verified empty reference, B is a photograph after completion, C is a later pair and D is the projection of that job's deposited paths. No C here is a verified live pre-start inspection. The production comparison ran as an offline optical replay with timing assumed only to reach the image code. None of the following results authorizes dispatch.

| Evidence | Usable for | Limit |
| --- | --- | --- |
| 114 distinct video files, including 29 historical copies, 60 earlier study jobs and 25 additional completed job records | The 25 new recordings contributed 187 original-resolution samples from 2,439 decoded frames. Each saved image matched a fresh sequential decode. Slicer metadata indicated 21 PETG-family and four PLA jobs. | Three printer-local archives supplied the broader study. The new jobs concern one printer across several historical views. The named Shadow Vault share could not be resolved or verified through existing mappings. No claim of full NAS coverage. |
| 79 linked G-code copies, 76 unique payloads | 51 earlier video links, 25 new links, three natural still jobs. Across these, 206 object groups and 11,841,673 path segments. | Completed history, a scoped job ID, unambiguous video association, pre-existing toolpath, time order, size, digest and filament cross-checks were used. Filament deltas recur by preamble. These checks cannot authenticate the exact bytes a controller executed. |
| 16 reserved jobs T and nine fresh confirmation jobs Q | Independent reviewers marked terminal photos without predictions. T04 ended on gray. Q05 has no defensible outline. Q07 repeats T10's exact toolpath. Primary outline denominators are 15 and seven. | Never pool these with the old training or review material. Keep Q07 as a separate repeated design. Two further repeats exist within earlier work. Q06 and Q09 contain tangles or displacement despite completed status. Their outlines remain in the visibility test. |
| 44 historical or updated still comparisons | 43 chronological rows, with 14 occupied views or repeat observations of six placements and 29 empty observations. N01 runs backwards and is excluded. | Three staged placements have removals but lack proven toolpaths. Three natural placements have geometry but lack verified later empty controls. No job supplies every required stage including genuine timelapse, verified removal and fresh C. |

Development used previously seen video jobs and a prior appearance bank. Eight effective camera fits used 36 examples including one natural still. Earlier validation photos used for fitting are development evidence in this study. T stayed outside fitting. After first scoring we corrected parser and renderer defects and removed future-frame view selection. The additional soft combination, wider margin, off-part controls and previous-plane comparison are exploratory on T. We locked the method before opening Q, accepted a previously unseen pre-layer tool-zero selector after checking the syntax, and left model weights, camera parameters and decision rules fixed. All other file changes and study outputs are covered by a separate final private manifest.

## Detection and interruption ledger

The same common reference-gap and scene-veto screen applies to all 43 rows. P means a localized obstruction indication, E an empty match and U an inconclusive observation. An occupied E is a miss. A U interrupts normal use even on a clear plate. The table reports optical indications. An alarm on a paired empty control prevents credit for part-specific detection.

| Method | Occupied P / miss / U | Empty matches / false alarms / U |
| --- | ---: | ---: |
| Existing comparator | 13 / 0 / 1 | 12 / 6 / 11 |
| Original compressed completion comparison | 13 / 0 / 1 | 12 / 6 / 11 |
| Local surface verification alone | 12 / 0 / 2 | 3 / 0 / 26 |
| Statistical reference spread alone | 11 / 0 / 3 | 3 / 0 / 26 |
| Select a reference by off-plate brightness | 13 / 0 / 1 | 3 / 14 / 12 |
| Match any earlier verified burst | 13 / 0 / 1 | 12 / 6 / 11 |
| Require all earlier bursts to match | 13 / 0 / 1 | 3 / 15 / 11 |
| Recheck only a localized alarm using a single local surface reference | 13 / 0 / 1 | 13 / 5 / 11 |
| Same recheck using selected, median or statistical references | 13 / 0 / 1 | 13 / 5 / 11 |

The occupied rows break down into five indications and one reference gap across six staged views, one indication for a natural open part, five for one low multipart print including the overnight observation, and two angles of a single subsequent batch. Each group had zero empty matches. There is insufficient data to estimate category reliability. Do not pool camera angles as independent placements or infer 99% from these numbers.

Of 151 candidate reference frames, 72 belonged to three earlier owner-clear bursts per view across six views. The bursts cover one short interval. Another 24 later controls stayed out of the bank and 55 visually empty gap images lacked verification. The bank has little lighting diversity. No verified nighttime reference was available. The later burst overlaps the staged baseline. The selection zone can include tall material. Median color and bounded per-pixel median absolute deviation did not improve upon one reference. Matching any burst produced no observed false clearance, with too little evidence to rule out that risk. Never learn an empty view from a successful job or an unknown bed.

D28 alone changed, from a wall-shadow alarm to an empty match with restored markings and no residual in the local screen. D02 and D03 retained boundary changes away from the old object. D05 and D06 had shadow or light changes near hardware. D10 had weak edge agreement under glare. D24 and D25 were baseline matches with misleading cable or support features in prior experiments. D14 had a reference gap. The detailed private gallery shows each decision and residual. See also the [earlier diagnostics](recognition.md). A single known improvement does not justify overriding the comparator.

## Geometry and viewpoint

Read five observed OrcaSlicer builds as text. Track units, axis and extrusion modes, XY endpoints, Z, feature, layer, width, object scope, I/J arcs and recovery of retractions. Ignore startup purging, travel, stationary extrusion and Z-only lifts in the nominal model. Before closing review we fixed feature inheritance across layer markers, separated startup debt, rejected malformed motion fields and checked variable layer height with both endpoints. The stricter reader reproduced all 70 original revised path arrays exactly. The nine later files included a pre-layer tool-zero selector. No tool changes during deposition were inferred. Firmware macros, pressure, exact line volume and warping are outside this reconstruction.

Retain centerline bounds and minimum-area long-axis orientation for each object. The orientation has a 180-degree ambiguity and becomes unstable for square parts. Retain supports, interfaces and brims separately. Three of the first 70 files reported heights 0.20–0.414 mm above the highest deposited path. Among all 79 copies, 21 contained support and four brim or skirt paths. Sampling each tenth path in the earlier 51-file audit found support and brim endpoints more than 0.5 mm outside the slicer polygons, reaching 18.8 and 13.9 mm respectively. A slicer polygon alone can cut away real plastic.

The existing plate model is a provisional plane. Its visible limits do not identify physical corners behind occlusions. We used slicer bed dimensions, deposited points and independently outlined development material to fit perspective hypotheses, with peripheral SIFT matches selecting the nearest view separately at each stage. The fit uses yaw, tilt, roll, center offset, focal scale, depth, height coupling and one radial term. Effective center distances were about 222–494 mm and horizontal fields about 54–94 degrees on a resampled 600 × 350 grid. Several fits imply weak or implausible tilts. These are underdetermined image mappings, not physical lens measurements. Private camera tables give each fit and its support. Historical views and resting arrangements without a credible match remain unqualified.

On T, projected height improved job-mean distance from 26 independently marked visible crests to the nearest final-layer path in all seven usable jobs, from 54.09 to 30.75 grid pixels. Seventy contact marks across 15 jobs averaged 11.94 pixels to a first-layer path. The worst single contact and crest errors were about 90 and 111 pixels. These are distances to nearby material without known point correspondences. The upper silhouette boundary alone had mean vertical error 9.6 pixels. It can align while the projected individual feature is far away. T04 had zero matched sites. One of the two natural batch views had only one. Forced overlays in weak views are failure diagnostics.

## Outline experiments

Intersection over union (IoU) is overlap divided by union of predicted and annotated pixels. A missing mask on a labeled image scores zero. Boundary and centroid errors require nonempty shapes. Read the eligible counts in the matrix. IoU measures visible outlines and cannot be read as detection probability. The camera views include compact objects, narrow towers, open structures, shallow rails, a large channel and batches. Per-job rows separate appearances. They cannot support category-level removal rates.

| Method | T mean IoU, 15 | Q mean IoU, seven new labeled designs |
| --- | ---: | ---: |
| Projected 3D boxes | 0.313 | 0.468 |
| Slicer polygon and height | 0.375 | 0.481 |
| Per-layer convex outlines | 0.361 | 0.509 |
| Deposited paths | 0.380 | 0.523 |
| Thumbnail alpha fitted to projected box | 0.221 | 0.357 |
| Progression with geometry | 0.303 | 0.444 |
| Geometry-seeded GrabCut | 0.438 | 0.574 |
| DINOv2 neighbor prompts and MobileSAM | 0.623 | 0.575 |
| Projected box and MobileSAM | 0.558 | 0.642 |
| Per-object geometric prompts and MobileSAM | 0.488 | 0.614 |
| Soft combination, exploratory on T and frozen for Q | 0.658 | 0.680 |

Flattening the footprint yielded 0.099 on T. The earlier plane and fixed scale transferred poorly at 0.009. Suppressing relative vertical motion dropped deposited-path IoU to 0.155. Removing the radial term yielded 0.366. A six-pixel margin raised path recall from 0.514 to 0.724 and reduced precision from 0.475 to 0.371. The two controlled ablations used the same renderer and stage. Bounding boxes are cheap, but filled volumes consume holes and intervening hardware. The outer skin with auxiliaries scored 0.376. Rendering every path gained little over the prism on average.

Pose matters more than path detail. On the first nine usable T jobs, automatic image prompts averaged 0.642 against 0.251 for per-object geometry prompts. On the remaining six, those scores reversed to 0.594 and 0.844. Camera group, resolution, object and frame cadence changed together. Restricting image masks to the projected region raised precision to 0.739 but dropped recall to 0.601 from 0.868. Even a wider experimental gate averaged 0.583. Hard cropping can discard the object.

The soft combination adds nearby material supported by both a projected path and an independently prompted geometric mask. When the image proposal is empty it tries that mask alone. T07 recovered to 0.798 and Q03 to 0.762. The latter is a long rail. Q showed three improvements, three declines and one tie. Without the rail the mean was 0.667 versus 0.671 for the image method. A post-hoc fallback-only calculation averaged 0.676 on T and 0.684 on Q. This simpler calculation isolates the benefit. It has no untouched validation of its own. Q05 lacked a reliable visual outline. Q07 repeated T10 and is reported only in the inclusive confirmation column.

## Time, shape and identity

A first video frame is a progression anchor with unknown bed state. No video supplied a measured mapping from frame to layer. In the earlier 51 jobs, none of the frame counts equaled the layer count. Frame requests preceded deposition, and one video had only 218 frames for 837 layers. A height fraction from frame order is approximate. Comparing early and final frames by appearance selected moving hardware and lighting changes, yielding near-zero overlap on T. Adding middle-frame persistence gave 0.024. Intersecting unfiltered residuals with a padded projection reached 0.362, exceeding the 0.303 growth variant. Real shadow growth can follow the plastic. The fusion vote combining geometry, temporal, segmentation and patch evidence scored 0.391.

An embedded thumbnail retains slicer color and perspective. Stretching its alpha silhouette into the projected box cannot reproduce a camera angle. Largest-contour similarity to the automatic image mask was 0.516 for thumbnails and 0.546 for projected material. Canny edge proximity was 0.836 and 0.864. Hardware and internal edges can inflate that proximity. A largest contour omits other parts. Neither measure establishes identity.

| Late frame to terminal frame, 15-way retrieval | ORB | SIFT | DINOv2 | CLIP |
| --- | ---: | ---: | ---: | ---: |
| Full frame | 15 | 15 | 13 | 14 |
| Upper strip control | 12 | 13 | 14 | 12 |
| Automatic image mask | 12 | 6 | 13 | 8 |
| Projected box | 14 | 8 | 12 | 10 |
| Projected material with margin | 14 | 8 | 15 | 13 |
| Fused proposal | 15 | 8 | 15 | 11 |
| Mask shape on uniform pixels | 0 | 0 | 14 | 12 |

The upper 80 rows exclude all reviewed terminal outlines. The same known toolpath also shapes the query and gallery crops. This task rewards view, background and mask similarity. Geometric ORB fusion identified 15 recordings but transferred outlines at only 0.369 IoU, below 0.469 for image proposals. Against a common image-mask gallery, original thumbnails identified seven jobs with DINOv2 and four with CLIP. Monochrome projected shapes gave four and three. A missing T07 gallery crop counted as a failure. No unknown-job rejection or retained-part specificity follows from these results.

## Targeted A/B/C/D comparison

A/B residual color, normalized contrast and novel edges within D provided a template. Both C images had to support its features. The independent surface branch also checked footprint appearance, surface markings, boundaries and wider residuals. Failure to match B could only become an empty hypothesis with positive surface evidence. The earlier whole-scene inspection ran independently. Missing geometry or weak evidence has no production effect.

All six geometry or thumbnail regions produced seven positives and one inconclusive across eight observations of three occupied jobs. The overnight monochrome image yielded the inconclusive. The original whole-scene path was already positive on all eight. Replacing the region with a reviewed object mask gave the same seven positives. When we excluded the annotated part plus 16 pixels from the padded region, both views of the same batch still scored positive. A stable piece of hardware, lighting or shadow can explain a score. The experiment cannot distinguish the exact cause from those two views alone.

Two natural jobs also had intermediate in-job stills. Approximate elapsed-time geometry plus two growth masks and A/B/C produced five positives and one overnight inconclusive in six observations. These are sparse time proxies. The other batch lacks intermediate stills. Actual video progression and complete A/B/C/D cannot be jointly tested on a verified removal here. Replaying earlier empty pairs backwards gave eight padded-region matches, just four distinct comparisons. They have zero weight as removal trials.

## Practical ranking

1. **Keep the existing whole-scene decision.** The simplest candidate for reducing interruptions remains a conditional local surface comparison. Its only improvement was D28. No additional reference storage, service or operator step is justified.
2. **For offline localization, use image prompts first.** If they find nothing, a projected prompt may recover a missed part. Keep the full image. Cache a per-job region only with an independently credible view and job link. No present evidence supports making this an admission check.
3. **Use a height-aware polygon for the simplest geometric prior.** Detailed paths help with irregular supports, holes and multiple objects. Their average benefit does not justify continuous analysis. No evidence warrants routine processing of timelapses, thumbnail matching, a lighting library, an ensemble vote or a second identity model.

The workstation parsed 70 files in a median 963 ms each, using three concurrent worker processes. Maximum observed per-worker peak was 88 MiB. Across 20 terminal or natural views the median main render took 82 ms, with a median cache of 7,590 bytes including controls. Reload took 9 ms. Median target comparison was 108 ms. The previous optical replay including optional evidence took 148 ms. DINO neighborhood extraction including the prior classifier took 186 ms. MobileSAM encoding took 106 ms, appearance decoding 118 ms and per-object decoding 85 ms. These are individual operation medians, not a summed end-to-end latency guarantee.

See the cost CSV for p95, mean CPU milliseconds and process high-water memory. Shared-process peaks reached 722 MiB during segmentation and 1,156 MiB during retrieval, including resident models. Median device utilization was zero in 250 ms samples, with p95 around 78% during guidance and 41% during retrieval. Other workloads shared the GPU, so samples cannot attribute device memory or load to a single method. The four graph files total about 222 MB. Models, libraries and raw timings remain private. No printer-host resource claim is supported.

A policy change needs separate owner approval and causal, matched observations of substantial prints retained and removed, with a verified reference, comparable lighting, known job geometry and fresh pre-start evidence. Clear controls must pass, and coverage and timing remain mandatory. The existing 99% objective remains unverified. No new calibration, camera movement, storage policy, runtime, live configuration, admission decision, pilot promotion or release resulted.
