# Lighting and camera qualification review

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

Two additional time intervals were acquired privately with four JPEGs from each of three existing sources. In the first, two views showed changed geometry, yielding two disturbed pairs and two localized differences. The third plate looked empty and matched, but both surrounding scenes differed. Review localized an apparent shadow behind the gantry. It displaced visible edges against both prior references. That interval became diagnostic data. Suppressing above-plate differences on a matching bed would also have cleared all four simulated head shifts in an independent challenge. Keep the hold and count it as a nuisance in the visually empty screen. No owner-confirmed state or trustworthy capture clock was available for this interval.

All three views in the second interval had changed geometry. Three comparisons were unstable and three had localized changes relative to the post-removal references. None cleared. These are checks on changed scenes, excluded from both the empty and completed-print denominators. No job state is inferred from an image.

## Pass 5 · Ordinary use

Preserve existing one-time setup and approval. Automatic compensation runs in the existing on-demand worker. No new prompt, service, retry, control, camera setting or requirement to teach another lighting state. Calibration never learns from an unknown plate. A failed view can still interrupt normal printing. The [physical pilot](pilot.md) must measure the interruption, even if the operator can clear it in one click.
