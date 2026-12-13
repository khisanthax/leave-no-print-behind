# Lighting and camera qualification review

**Follow-up on December 13.** The [fixed-camera audit](robustness.md) traces the remaining holds by angle, records the area-sampling and reflection corrections, and preserves the failures found during independent review. The measurements below describe earlier revisions.

Review [a3eee0a](https://github.com/khisanthax/leave-no-print-behind/commit/a3eee0a) against the [product requirements](regions.md#completed-print-acceptance) and [prior measurements](camera-acceptance.md). Keep a stable mismatch, an unusable camera, verified clearance and a successful job distinct. No live installation or job was part of this study.

## Pass 1 · Baseline and evidence

The clean checkout was at the external baseline with no intervening changes. A separate replay verified image hashes, then exercised the actual comparator. All 12 matched-angle empty comparisons across the main lighting transition held, ten on the plate and two in the wider structure. Using earlier references gave two matches, eight plate differences and two scene differences. The two shorter delayed sets each matched 10/12. All three previously staged placements produced localized changes in their matched conditions. These old images are development data.

The synthetic generator changed brightness uniformly or added a mild neutral shadow to a sharply textured bed. It missed the combination of changing color temperature, locally lit structures, noisy smooth patches and moving glints. Testing individual components hid failures in the second, wider scene check. Adjacent frames and angles are not independent placements. Use the complete comparator and keep each new interval separate until the candidate is frozen.

## Pass 2 · Camera alternatives

Two existing uStreamer routes were sampled on their hosts using read-only loopback JPEG requests. Each yielded three successive online frames. Ran the actual timing parser offline at the **observed host receipt times**, without shifting a clock. Capture and wall times both advanced. Ages were 80–91 ms on one source and 48–57 ms on the other. This checks timing on the observed route. It does not validate a deployed worker, physical coverage, a disconnected sensor or an overdue job.

Support registered native snapshot and stream siblings in addition to the matching action aliases. Require exact route, source binding and per-part timestamps. Where present, dequeue time must agree with the capture interval. [Legacy device timestamp](https://github.com/pikvm/ustreamer/blob/v6.36/src/libs/capture.c#L420-L423) · [Current capture implementation](https://github.com/pikvm/ustreamer/blob/master/src/libs/capture.c#L441-L448) · [Native paths](https://github.com/pikvm/ustreamer/blob/v6.36/src/ustreamer/http/server.c#L175-L177).

The three registered go2rtc sources returned 12 JPEGs without capture headers or a usable EXIF date. The supplemental view supplied a snapshot through the existing camera interface. All four lack verified acquisition timing in the available evidence. The [JPEG handler](https://github.com/AlexxIT/go2rtc/blob/master/internal/mjpeg/mjpeg.go#L140-L150) and [MJPEG writer](https://github.com/AlexxIT/go2rtc/blob/master/pkg/mjpeg/writer.go#L14-L25) do not supply the necessary clock. [MP4 media durations](https://github.com/AlexxIT/go2rtc/blob/master/pkg/mp4/muxer.go#L107-L168) and [rebuilt RTSP packets](https://github.com/AlexxIT/go2rtc/blob/master/pkg/rtsp/consumer.go#L120-L130) cannot establish exposure time. A blanket trust option, repeated download, extra camera server or decoding service would not solve this. Keep previews available. No manual clock setup was added.

## Pass 2 · Comparing lighting strategies

The global exposure ratio and per-channel offset left edges at separately illuminated markings. A smaller local correction on only the bed still tripped the surrounding-scene check. Matching several explicit references helped in the [earlier experiment](camera-acceptance.md), but required more calibration and still left differences. A second camera can cover a known clipped region. Letting its match overrule a mismatch in another view would lose evidence of a tall print. No voting, geometric alignment or learning from unknown beds.

We compared fixed brightness differences, contours, a bounded affine fit to luminance in a 25-pixel neighborhood, and separate chromatic evidence. The local fit estimates gain only from corresponding detail. Texture in both exposures can reduce the influence of a shared pattern. All samples stay at their measured locations. Constant patches need no grain. On the first normalized prototype 9/12 delayed pairs matched. Unbounded correction at stationary edges created new outlines. Limiting that effect and retaining an independent contour check improved a prototype replay to 12/12 with all three staged placements still held.

## Pass 3 · First integration and rejection

The prototype score did not carry over. In the first combined implementation a chromatic check held both comparisons of a reflective view across the main transition. A weighted long-edge test also tripped on two later controls. The 35 existing comparison and visual tests all passed. Several tested only the short-interval image pair, so could not expose regressions against the stored empty reference.

An independent renderer projected dimensions, sidewalls, casts, grain, transmissions, refraction, shadows and outlines through two perspectives, then added sensor noise and JPEG compression. The following counts use one pair per placement. An occupied comparison with a failing empty control gets no detection credit. A scene-only veto also earns no detection credit.

| Development panel | Empty matches | False localized holds | Inconclusive empty | Localized with passing control | Miss with passing control | Scene only with passing control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| External baseline | 11/24 | 10 | 3 | 54/55 | 1 | 0 |
| First integration, rejected | 19/24 | 2 | 3 | 87/95 | 7 | 1 |

The denominator changes with empty usability. Across all 120 occupied challenges the first candidate returned 101 localized, eight clear, ten lighting failures and one scene change. The original returned 109 localized, one clear and ten lighting failures. A diagnostic with separate synthetic empty references at each lighting state gave the original 23/24 empty matches, 113/115 attributable detections, one scene change and one miss. A new setup step still would not resolve the problem.

A matched tall post had only 52 pixels above six luma levels of contrast even in an identical-noise comparison. Other misses included translucent material and four faint textured rails. A reviewer independently reproduced eight small head shifts and 18 nearly equal-luminance color changes that all cleared incorrectly. Eight of 14 empty exposure controls held. Multiplying by a varying texture weight generated edges at fixed lettering. Subtracting a local color cast removed genuine object boundaries.

## Correction and saved approvals

- Preserve the individual image, quality, stability, placement, glare and timing checks. Compute the local lighting model on the plate and separately on the supported scene pixels. Check grain loss, connected shape changes and displacement along stationary edges. A photometric fit cannot move any pixels.
- Add a comparison of the two-frame mean to the empty mean, using 5- and 25-pixel RGB neighborhoods. This recovers faint stable outlines and changes in color, including a weak post. Weight this extra evidence by existing texture and available support at the image boundary. It can only add a mismatch.
- Require evidence beyond the plate for a strong warm cast. A change confined to the plate cannot establish a scene-wide change in white balance.
- Preserve each existing strict or measured-noise comparison until deliberate empty recapture. The saved archive distinguishes the new model per camera and position. An existing approved reference must never silently adopt it. The same approval binding applies after recapture.

### Follow-up corrections

The next candidate recovered the 18 color challenges and all 14 exposure controls. It still missed seven of eight shifted heads. The projection of a narrow moving edge can disappear inside a tile. Comparing opposing signed steps along a short straight segment recovered all eight, including a three-pixel shift in the source image. A disappearing-edge test alone incorrectly flagged changes on illuminated empty hardware. The final checks compare both the local gradient and displacement, without registering away any motion. [Reproduction](../tests/test_structure.py).

A faint RGB comparison recovered the original weak post, but a single noisy blue channel then caused two additional holds, and a dark matched block cleared under partial shadow. Combining perceived brightness with the largest channel change and requiring spatial support recovered that block. A translucent panel on a pale grainy surface exposed a further sensitivity to how the contour crossed block boundaries. Test it across placements and noise draws, alongside the real delayed empty controls. No frame used in these adjustments remains independent validation.

The acceptance reviewer found that an old worker could have interpreted a new reference as strict after rollback. New adaptive archives use format 4. The actual reader extracted from a3eee0a accepted a freshly generated strict format 3 archive and rejected format 4. The current worker read both. [Mixed model and recapture checks](../tests/test_archive.py) also verify selector isolation. [Upgrade instructions](operations.md#upgrading-saved-views).

## Pass 4 · Real camera evidence

The owner-staged images show three placements. Two show open shapes and one shows a bulky object. The post-removal image pairs are their controls. Each produced a localized hold, including both repeats in all six angles. One arrangement needed the existing second empty pair after a disturbed view. All three arrangements matched their saved controls once stable. These were offline image decisions. Each partial map covered just 36 of 64 cells, and one view required complementary coverage of clipped cells. No arrangement earned automatic clearance.

Changed-light replay included five projected shapes in new locations on each of the six real views. All 30 overlays gave localized changes against the earlier reference with a matching later control. One reflective angle still required complementary visibility. They exercise perspective and real backgrounds. They cannot replicate a real material or count as additional physical placements.

Two additional time intervals were acquired privately with four JPEGs from each of three existing sources. In the first, two views showed changed geometry, yielding two disturbed pairs and two localized differences. The third plate looked empty and matched, but both surrounding scenes differed. Review localized an apparent shadow behind the gantry. It displaced visible edges against both prior references. That interval became diagnostic data. Suppressing above-plate differences on a matching bed would also have cleared all four simulated head shifts in an independent challenge. This revision retained the hold and counted it as a nuisance in the visually empty screen. See the [later mask correction](#automatic-structure-mask). No owner-confirmed state or trustworthy capture clock was available for this interval.

All three views in the second interval had changed geometry. Three comparisons were unstable and three had localized changes relative to the post-removal references. None cleared. These are checks on changed scenes, excluded from both the empty and completed-print denominators. No job state is inferred from an image.

## Pass 5 · Ordinary use

Preserve existing one-time setup and approval. Automatic compensation runs in the existing on-demand worker. No new prompt, service, retry, control, camera setting or requirement to teach another lighting state. Calibration never learns from an unknown plate. A failed view can still interrupt normal printing. The [physical pilot](pilot.md) must measure the interruption, even if the operator can clear it in one click.

## Pass 6 · Independent challenge and second correction

The first shift fix only searched a short distance and only in luminance. A fresh review found a head with 18 levels of contrast displaced by 20 source pixels, and a blue-channel change of 40 levels displaced by six. All 16 trials across two codecs and four noise seeds incorrectly matched. The final method checks opposite signed changes along a supported line in each color channel at any separation. The same independent reviewer got 16/16 holds after correction and 16/16 stationary matches.

A four-block rule for weak outlines still missed a translucent panel and held a clear control. A shorter run can join unrelated noise. The final [comparison](../lnpb/lighting.py) keeps compact evidence and requires seven connected neighborhoods at the faintest contrast. This separated the longer panel boundary from transient single-channel noise. Repeated the two affected placements under eight noise draws. These repetitions are regression checks on two objects.

### Delayed real-image replay

[90c1305](https://github.com/khisanthax/leave-no-print-behind/commit/90c1305) compared with a3eee0a. The entries count complete view pairs. A matching reflective view still depends on another simultaneous view covering its blind cells. All historical rows are development evidence.

| Empty comparison | Original matches | Current matches | Current localized differences | Current wider scene differences |
| --- | ---: | ---: | ---: | ---: |
| Same session repeats | 18/18 | 18/18 | 0 | 0 |
| Earlier reference, first delayed interval | 10/12 | 10/12 | 2 | 0 |
| Earlier reference, main transition | 2/12 | 2/12 | 6 | 4 |
| Post-removal reference, main transition | 0/12 | 12/12 | 0 | 0 |
| Later reference, following interval | 10/12 | 12/12 | 0 | 0 |

The two remaining differences in the first interval came from one angle with lost texture correspondence and displaced scene structure. For the earlier reference across the main transition, four angles showed displacement evidence, including one that also lost texture. A fifth showed loss of grain. The sixth matched. Separate the result from known changes in printer position. Those differences may be nuisance holds on empty plates, but there is insufficient evidence to dismiss them as illumination alone. They remain in the table. The prior final burst had five usable comparisons on an unchanged arrangement, all matching, one unavailable pair and six held comparisons with changed geometry. No download failure is a match.

### Detection and false alarms

[Full synthetic results by view and shape](lighting-results.txt) · [Reproduction](testing.md#local-lighting-regression). Each cell reports credited detections over **all** occupied cases. An occupied match counts as a miss. A veto with a failed control or a disturbed pair is inconclusive. No occupied matches occurred in these four final panels.

| Substantial shape | Development 0 | Development 4 | Independent 0 | Independent 1 |
| --- | ---: | ---: | ---: | ---: |
| Bulky block | 23/24 | 23/24 | 24/24 | 24/24 |
| Tall narrow post | 23/24 | 24/24 | 24/24 | 24/24 |
| Broad low panel | 23/24 | 24/24 | 24/24 | 24/24 |
| Long rail | 23/24 | 24/24 | 24/24 | 24/24 |
| Open or irregular part | 23/24 | 24/24 | 24/24 | 24/24 |

23/24 is 95.8% observed and 24/24 is 100% observed. These simulated categories include matched colors, dark, translucent and clear materials. The four cameras in each panel covered two high and two oblique projections. In development 0 each shape was credited in 6/6 trials per view except for the high pale textured view at 5/6. In development 4 only the oblique pale smooth view lost credit for a bulky case. The independent renderer gave 6/6 in each category per view in both variations. The second variation was reserved until the last geometry correction. The first was rerun after review. Neither informed tuning.

- **Empty controls.** Development 0 matched 23/24. The high pale textured view under partial shadow was disturbed by a near-threshold edge inside the pair. Five localized results under that control remain unverified. Development 4 matched 24/24 with one disturbed occupied pair. Fresh-pair simulation through the worker matched the empty bed and localized the bulky part on the second attempt. Score the first attempts as recorded. No extra click was required for either retry.
- **Independent controls.** On the separate renderer the baseline had two false localized alarms in 24 empty trials. Both final variations matched 24/24. The renderer varied framing, lighting, placement and projection, including warm cast, diagonal spill and shadow, gradient and a local highlight. Windows used Pillow 13 and NumPy 2.2.5 for this supplementary challenge. The reproducible Linux panels used Pillow 12.3 and NumPy 2.5.5.
- **Other outcomes.** In each panel 24/24 disturbances held, four outside-region controls matched and 24/24 faint rails localized. Chips localized in 3/4, 4/4, 4/4 and 4/4 respectively. The [historical strict benchmark](regions.md#synthetic-results-by-fixture) still has 48 faint misses and 48 optically identical misses. No new scrap-specific rule.
- **Cost.** On this lab machine, median and 95th percentile time per view were 45/179 ms and 48/190 ms for the development panels after decoding. A separate two-camera simulated worker test with 1280×720 JPEGs took 1.640–1.815 seconds and peaked at 76,720–79,284 KiB per process over five runs. The workloads differ. Neither measures printer-host latency, idle power or live memory use.

### Software regression record

98 Linux unit tests passed. The existing 864-case benchmark matched its recorded outcomes. Both pinned native stacks, workflow, qualification, installer, updater, reliability and browser suites passed in the isolated lab. Those integration checks exercise the preserved strict path and application workflows. The additional lighting panels and 98-test run include the final comparator. No installed printer was tested.

All 31 browser checks passed, including 13 commissioned simulations with zero prompts or extra actions and seven one-click recoveries of the original file. The lab exercised motor disable, restart, idle transitions, queue behavior, background changes, alternative positions and complementary cameras. Dismissal left the request held. The existing end routine ran once per successful file. One- and two-camera setup still took seven and 19 actions respectively. The results demonstrate interface behavior under simulation. They do not predict how often real camera evidence will require that interface.

## Pass 7 · Product acceptance

The main empty lighting transition improved and the staged placements still held. Release and automatic qualification remain open. No user control, live profile, printer setting, end routine or deployment changed. There is no owner-verified overnight pair in this cycle, no new independent physical placements, no evidence sufficient for a ≥99% physical claim and no measured rate of interruptions on live jobs.

The next low-effort step is a **camera-only paired screen** on one cold, idle printer with a timed view. Verify coverage and the natural park, take an owner-confirmed empty pair, place a finished bracket, remove it and repeat the empty check without shifting hardware. Repeat after an ordinary daylight-to-artificial-light transition and overnight. Reserve another day and placement for validation. If clean, try a tall narrow post, broad low panel, rail and irregular open part across center and edges. Include dark, pale, plate-matched and translucent finishes. Record the matched empty control, localized change, miss, uncertainty, latency and interruptions for each category and angle.

A shadow or a hidden region may require a different **verified** view for qualification. No algorithm can certify an unseen area or recover a trustworthy exposure clock absent from the source. Do not approve an unknown scene, override a valid geometry mismatch or ask for a routine second reference to make a test pass. The [cold job screen](first-screen.md) requires separate explicit approval, as do installation, live changes, promotion and release.

## Automatic structure mask

December 12 follow-up to `79e2132`. The projected plate matched in both original shadow pairs. The automatic scene polygon expands upward to include the parked head, rail and space for tall objects. In this view it included 45,457 pixels at comparison resolution, of which 17,719 belonged to the plate. A moving band of shade on the wall behind the rail produced apparent contours and edge displacement inside that polygon. The separate scene check could therefore veto a correct plate match. The source-resolution boundary exclusion worked as designed.

[The revised mask](../lnpb/vision.py) applies only during comparisons to a saved scene. The full plate comparison still runs first. Inside the automatic polygon we keep the plate and two 8-pixel blocks above its rim, then retain contrast boundaries in **either** image with room on both sides. This covers a disappearing head and a newly visible tower. Local contrast concentrated over one or three pixels distinguishes an edge from a gradual ramp. A long faint boundary between quiet surfaces also contributes, since resizing can soften a hardware outline. There is no alignment that could undo a shift.

An explicit region or a reference without landmarks beyond the rim retains the full comparison. Motion during a pair, image quality, exposure, clipped cells, timing and combined coverage use their previous checks. Stored comparator selections are unchanged. There is no additional setup action, manual mask, calibration or dependency.

### Evidence and limits

- **Original diagnostic replay.** Two pairs from one visually clear interval each held against two references before the correction. Both pairs now match each reference through the calibrated worker. In the first comparison the revised region retained 35,460 pixels including the entire projected bed. The second reference is a cross-check on the same frames. This is development evidence with no independently confirmed empty state or capture clock.
- **Adversarial review.** A bed-only decision missed head shifts. Restricting the short-interval check lost a disturbance. Sharp edges alone missed softened outlines. Broadening every edge brought the shadow back. [New tests](../tests/test_background.py) move a diffuse shadow in both directions, move the head and rail independently, and insert a tower tip while every bed pixel stays identical. They also exercise resampling, missing outlines, explicit regions and low-contrast neutral and colored shifts well above the rim.
- **Limitations.** This selects visible boundaries, without identifying components by name or measuring coordinates. A sharp shadow can look structural. Defocus, matching colors, hidden parts or motion against a cluttered surface can still erase evidence. Older comparison methods can miss faint color-only changes. Movement between the two current images can still trigger recapture. A stable reference match cannot qualify an incomplete view.

### Regression review

| Evidence | Observed result |
| --- | --- |
| Previously staged objects | Open shapes 2/2 and bulky 1/1 localized. Two repeats per angle across six views. All stable removal controls matched. One arrangement needed the existing retry. Each map still lacked 28 of 64 cells. |
| Changed scenes in the following interval | Six pairs across three views held. Three were unstable and three differed on the plate. In a separate diagnostic, the scene comparison with the projected plate excluded still differed on all 12 frames. Hardware and other scene differences coexist. No object credit or claim of isolated physical movement. |
| Delayed empty controls | Main transition 12/12 matches, subsequent interval 12/12. Earlier comparisons still matched only 10/12 and 2/12. The new mask does not resolve plate texture changes. |
| Projected shapes on saved images | Post, rail, panel, block and ring each localized in 6/6 views. One angle needed complementary coverage. |
| Linux development panels | Seed 0 had 23/24 empty matches and one disturbance, leaving 23/24 credit per substantial category. Seed 4 had 24/24 empty matches, 23/24 bulky with one disturbance and 24/24 in each other category. No stable empty alarms. Scraps localized 3/4 and 4/4 respectively. |
| Separate synthetic renderer | Variants 7 and 11 each matched 24/24 empty controls. Each localized 24/24 posts, 24/24 wide panels, 24/24 blocks, 24/24 rails and 24/24 crescents. Each held 4/4 displaced heads, 4/4 shifted gantries and 4/4 plate changes. All four outside-background controls matched per variant. Chips localized 3/4 and 4/4 respectively. Variant 11 was reserved until the last correction. |

The independently authored renderer was rerun locally. This follow-up used separate test and critical review passes by the implementing agent. No new human study or field trial took place. The Linux panels ran alongside other tests, with median comparison times of 79 and 75 ms and 95th percentiles of 558 and 576 ms respectively. Verify latency on the intended host. The 102-test suite and 864-case strict benchmark cover software regressions. None of these results establishes 99% physical detection or the frequency of interruptions on live printers.
