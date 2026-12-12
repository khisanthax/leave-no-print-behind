# Real camera compatibility and comparison

Historical evidence at `a3eee0a`. See the [subsequent lighting and camera review](lighting.md) for updated timing, replay and acceptance results.

## Baseline and method

Use [eec51f1](https://github.com/khisanthax/leave-no-print-behind/commit/eec51f1) as the external review baseline. Its successor [ba8fcb1](https://github.com/khisanthax/leave-no-print-behind/commit/ba8fcb1) added empty-control evidence and changed no code. Keep the [physical protocol](pilot.md) and [completed-print priorities](regions.md#completed-print-acceptance). Distinguish a usable video, a verified frame pair, an image decision and a real print request. A quality failure does not count as finding a print.

### Pass 1 · Reproduction

- Replayed the six empty views using the first pair for calibration and three disjoint pairs per view for comparison. All six failed calibration and all 18 further pairs failed the image checks. Three initial pairs had insufficient texture, two had clipped regions and one changed between frames. The last view was sensitive to a two-pixel outline shift. A second Python environment reproduced all 24 pair decisions. The five overlapping occupied and empty views also reproduced the earlier outcomes under both projections. Only one view offered a stationary object with a comparable park. Earlier paused and active jobs cannot measure finished-print detection.
- The first camera study had five working views. The sixth returned after a separate repair. Two USB feeds now offer JPEG and multipart JPEG. Both use the [older uStreamer capture and send fields](https://github.com/pikvm/ustreamer/blob/v6.36/src/ustreamer/http/server.c#L827-L834). The baseline expected [the later grab-begin spelling](https://github.com/pikvm/ustreamer/blob/master/src/ustreamer/http/server.c#L826-L835). An offset between the collection computer and sender clocks is a separate issue. Do not lower freshness requirements to accommodate it.
- Four go2rtc views supplied JPEG without capture times, including one through a viewer-page adapter. One was available only through the private fleet profile. Read-only probes of the same four sources found fragmented MP4 with advancing media fragments, no producer reference time box in the sample, and no time headers. Direct MJPEG returned no frames for these sources. The [go2rtc adapter](https://github.com/AlexxIT/go2rtc/blob/master/internal/mjpeg/mjpeg.go) supports cached or transcoded images. Neither an advancing playback timeline nor different JPEG bytes proves sensor age.
- The 62 original unit tests passed during this reproduction. The [synthetic fixture](../tests/scenes.py) repeats a strong grain pattern everywhere, clamps surfaces to a common projection, adds weak independent noise and models glare as a new white disk. The simulated cameras advertised one timestamp spelling. Those assumptions omit already-present markings, smooth areas, codec noise, changing reflections and working streams without a verifiable acquisition clock.

### Pass 2 · Design choices

Use trusted capture metadata on the existing route first. Check a direct stream only when its per-frame information can establish freshness. Keep ambiguous material out of automatic clearance. Avoid another server, permanent decoder, guessed clock, download-time fallback or mandatory time settings.

Compare an empty reference with the same scene at two scales. Require distributed live pixel changes and stable registration. Evaluate repeatable highlights against the reference and allow other cameras at the same park to cover a blind spot. Use spatially coherent residuals and outlines to distinguish objects from unrelated noisy pixels. Preserve strong, stable texture where available. Never infer a clear surface from a missing decision. Preserve the older strict path for existing reference archives.

Separate the original camera data used in development from a new reserved burst and unseen challenges. Count independent placements by category, empty controls, inconclusive views and operator actions separately. Never include printer identifiers, camera URLs, images or private image-derived files in this repository.

### Pass 3 · Implementation and regression

- [48fd345](https://github.com/khisanthax/leave-no-print-behind/commit/48fd345) added older uStreamer snapshots, a bounded multipart reader and same-origin go2rtc still preview. Both USB feeds returned a buffered first stream image over seven seconds old in one check after idle. Skip the first part and validate the next part's own capture and send times. Two real stream samples and 24 saved snapshot headers passed with **simulated sender-aligned time**. The collection computer differed from both senders by about 1.5 seconds. Neither sender was tested from a printer-host worker. No clocks were adjusted.
- Use the registered snapshot first. Only an automatic, unmarked snapshot on an exact matching action endpoint can use its registered stream alternative. Require advancing capture and wall clocks, an online source, bounded age and consistent route. A fast send clock cannot cancel a buffered frame's age. Reject mixed fields and mixed sources. Capture timing is a trust boundary. Two independently compressed copies of one exposure can differ across the whole bed. Reject unchanged decoded beds, but do not claim pixel variation detects re-encoding or a dishonest timestamp.
- [e2f1ebb](https://github.com/khisanthax/leave-no-print-behind/commit/e2f1ebb) added the [reference comparator](../lnpb/compare.py). Empty calibration selects the original path or records the measured 95th percentile of channel differences for the camera and arrangement. A live job cannot select a more forgiving mode. Keep structure in the relevant scene, texture where repeatable, signed color changes, connected outlines, distributed variation and the original file and motion checks. Compare the same pixels without aligning the head or plate. A saturated region can invalidate coverage even when the two pictures match.
- Both camera paths retain the same installation and one-time outline procedure. Old archives use their saved comparison path. No extra service, camera change, background analysis, dependency or job action.

### Pass 4 · Operator perspective

A working preview can be misleading. Setup explains the limitation on recognized viewer feeds before outlining. Automatic remains the default. Missing timing cannot be repaired by selecting a different clock. A short interrupted stream can use the existing retry. A disturbed empty calibration can replace its entire sample set once, within the existing retry budget. No automatic retry of a stable obstruction. A quality problem offers **Recheck**. A credible obstruction has priority over a poor alternate view and retains the commissioned **Bed cleared — Resume print** action.

The first browser rerun exposed an extra deadline on the first frame while waiting for the second. Restored the original transfer deadline on each acquisition and final deadline on the newest observation. Another run stopped after 26 checks when a quality error in an alternate position displaced the obstruction action. Corrected the message priority. The two-camera rerun passed 11 checks, then the complete browser run passed 31. Initial setup took seven actions for one camera and 19 for two. Reusing two cameras took five. The simulated commissioned path retained 13 silent starts and seven one-click recoveries. No actual start, interruption rate or owner time was measured.

### Pass 5 · Independent QA and corrections

Two fresh AI reviewers tested independent fixtures locally. [10f9f18](https://github.com/khisanthax/leave-no-print-behind/commit/10f9f18) preserves the review corrections before the final grain and recovery pass. See [timing tests](../tests/test_cameras.py) and [comparison tests](../tests/test_compare.py).

- One reviewer reproduced skew hiding stale data, mixed-route acceptance, partial reads skipping recovery and incompatible time fields. Repeat tests included 40 timing cases and mocked HTTP captures. A truncated response can retry once, but a malformed, stale or contradictory timestamp still fails.
- The other reviewer reproduced incorrect coverage on tilted full views, a matching panel hiding strong texture, stationary head lighting changes and diagonal misses. Converting only the resulting cell numbers left the window size dependent on projection. Now sample glare in plate coordinates before measuring area. The implicit and explicit full maps agreed on the side of the bed requiring another view and on two new disks. The wrong companion held and the correct companion passed. Fourteen stationary head exposures cleared and six simulated head shifts held.
- Signed pooling alone missed a pattern disappearing under a matching part. Require texture energy and correlation across neighboring strong regions. During a later experiment, suppressing alternating grain errors on all cameras cut detection of low-contrast textured rails from 42/42 to 5/42. Restricting compensation to noisy calibrations restored these cases but dropped high-noise rails to 13/24. Require the shared local grain to exceed the calibrated noise before compensating. Retesting recovered the previous 23/24 high-noise detections. The remaining miss was a synthetic five-pixel diagonal at 10/255 contrast. Its dimensions in millimeters are unknown.

| Independent synthetic challenge | Detected | Missed | Inconclusive |
| --- | ---: | ---: | ---: |
| Smooth surface, rails at seven angles, two widths and three contrasts | 42/42 | 0 | 0 |
| Repeatable grain, same sweep | 42/42 | 0 | 0 |
| Noisy textured surface, three angles, two widths and four contrasts | 23/24 | 1 | 0 |
| Replaced, shifted or inverted textured panels | 11/11 | 0 | 0 |

The ordinary rail and panel retest cleared nine matched empty controls. The high-noise control also cleared. These challenges reuse fixtures across revisions. Keep them separate from physical placements and the older [864 synthetic decisions](regions.md#synthetic-results-by-fixture).

See [selected software lab results](camera-lab.txt) and the [reproduction steps](testing.md#camera-changes). The suites ran across the correction cycle. The final unit and primary stack runs include the last grain adjustment. The browser exercised the same recovery fix before that adjustment.

### Pass 6 · Product acceptance on real images

The owner staged parts on three machines and then confirmed removal. All six angles show the changed occupancy. The 78 earlier originals were preserved. Of 144 new requests, 143 yielded images with recorded file and decoded pixel hashes. One returned HTTP 500. Files, camera details, mappings, private manifests and replay scripts remain outside version control. Acquisition used camera reads only. No print jobs were requested and no live configuration or hardware was changed.

Use paired frames of the same view with approximate inner outlines. Each outline covers a nominal 36 of 64 cells, with no surveyed physical mapping. This exercises the actual worker comparator and layout matching offline. No arrangement has approved full coverage or a qualified automatic timing chain. One overhead angle needed another view of the clipped cells. The first reference attempt in the two-angle set was disturbed near a reflection. A complete second set succeeded in replay. Exclude the disturbed reference from detection scoring.

| Owner-staged scene by appearance | Distinct placements | Localized change | Miss | Inconclusive after retry | Angles showing the change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two adjacent open pieces, oblique view | 1 | 1/1 | 0 | 0 | 1/1 |
| Two adjacent open pieces, side and overhead views | 1 | 1/1 | 0 | 0 | 3/3 |
| Bulky gray part, two oblique views | 1 | 1/1 | 0 | 0 | 2/2 |

Both occupied pairs per view showed localized differences. A repeat image, a second part in the same placement and another camera are not independent trials. These are unmeasured owner placements, with no qualified physical trial in any category. Tall narrow, long slim and broad low specimens still need physical examples. A separate offline challenge projected shapes into copies of actual empty backgrounds. Tower, rail, broad panel, block and ring each produced localized changes in 6/6 views. All six unmodified same-burst controls matched. The overlays simulate silhouettes without real depth, shadows or material reflections.

#### Empty controls and false alarms

Count image comparisons separately from requests. A stable mismatch is a nuisance candidate on a visually clear bed. A pair with bad timing, obvious motion, transport failure or unstable imagery is inconclusive. A match in a reflective view still needs coverage. Camera pairs within one burst are correlated.

| Comparison | Image matches | Localized changes | Scene changes | Other |
| --- | ---: | ---: | ---: | --- |
| Earlier development pairs, disjoint from their calibration | 18/18 | 0 | 0 | One view needs complementary coverage |
| First reserved burst against earlier references, final replay | 10/12 | 2 | 0 | Both changes on one view with slight apparent shift |
| Later visually empty burst against post-removal references | 0/12 | 10 | 2 | Lighting and scene appearance changed across the interval |
| Same later burst against earliest references | 2/12 | 8 | 2 | Alternative reference on the same test images |
| Next burst against the preceding later references | 10/12 | 2 | 0 | Two changes in one grainy oblique view |
| Last unused burst, one apparently unchanged machine | 5/5 | 0 | 0 | One other pair incomplete after HTTP 500 |

The first reserved burst originally had eight matches, three stable mismatches and one disturbed pair. The next delayed comparison originally matched eight of 12. These sets became regression data after diagnosis. On the last burst two machines had visibly changed geometry. All six of their pairs held, three from localized changes and three from instability. Exclude them from both detection and empty scores. Do not infer what jobs were running from the images.

A separate replay used two existing arrangement slots for the same outline with different lighting references. On subsequent empty pairs the one-angle and three-angle arrangements each matched twice. The two-angle arrangement still held twice. Both occupied repeats on each machine continued to hold, as did all four sets with visibly changed geometry. This was an offline experiment. Extra calibration can help some conditions but cannot substitute for stable views, verified timing or a coverage check. No new setup step was added.

**Acceptance remains open.** The same-session comparison works on smooth plates and repeatable markings. Substantial scene or lighting transitions still caused holds across all three arrangements. No blanket threshold change, automatic learning from unknown beds or relaxed geometry check is justified by these samples. Four untimed feeds remain preview-only and the two timed sources need host-side verification. No physical false-alarm rate, silent-start rate or ≥99% reliability claim is supported.

Next collect matched controls for each ordinary lighting condition and park, keeping an independent repeat in reserve. Challenge every candidate against occupied images under both conditions. Existing separately qualified arrangements are a possible control for reproducible lighting states. Do not create a new reference automatically. Verify the timing contract and complete coverage before requesting the [supervised cold screen](first-screen.md).
