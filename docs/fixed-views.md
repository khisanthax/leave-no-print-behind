# Fixed cameras and complementary detection

13 December 2026 · Current development plan after [7ea152d](https://github.com/khisanthax/leave-no-print-behind/commit/7ea152dab6a7cb675464f42b54d703124a2ee72a)

**Owner decision.** Treat camera mounts, angles, available sources, infrastructure and normal parks as fixed. This supersedes earlier framing suggestions. Make no changes to printer preparation, camera placement or routine user actions. Keep the [existing requirements](regions.md#completed-print-acceptance) for timing, coverage and promotion.

## 1. Decision and evidence standard

A print occupies space. A hidden base does not necessarily hide its sides. A long rail can enter a neighboring view. A wide but low panel can disappear between two fields of view. Test the same placement in each camera. Do not turn a majority of clear views into clearance, count repeated angles as separate placements, or use images from other parks to fill a gap.

The earlier crops each used the same provisional 6×6 rectangle on the 8×8 grid. Their union is still 36 cells by construction. The other 28 are **unverified**, not a measurement of physical blindness. The crops do not share a validated physical transform. No per-printer blind-area percentage can be inferred from them.

## 2. Per-arrangement evidence

These anonymous identifiers describe [the six existing views](acquisition.md#4-six-view-comparison). One timed camera can be studied without waiting for the other printers.

| Arrangement | Existing views | Owner-staged result | Main uncertainty |
| --- | --- | --- | --- |
| Single | Network 1 | One open-parts placement localized at its one angle | A different natural park obscured much of the bed. No timed source or independent angle. |
| Three views | USB 1, Network 2, supplemental overhead Network 3 | One open-parts placement localized from all three angles | The timed crop loses near and side regions. Overhead glare and partial obstruction. The supplemental source is absent from the tested Moonraker registry. |
| Two views | USB 2 and Network 4 | One bulky placement localized from both angles | Both pictures crop the near surface. Their physical overlap at the front edge is unknown. First diagnostic candidate. |

Two disjoint pairs per angle reproduced the staged changes. Paired stable removal controls passed with the existing retry for one disturbance and complementary visibility where required. This is three historical placements, no new physical trials and no field rate. There is no verified physical miss in this tiny set. It does not test every blind spot.

## 3. go2rtc and acquisition compatibility

The three registered network views each supplied 50 more MP4 media fragments in a bounded read-only sample. A length-prefixed AVC scan parsed 34, 54 and 54 NAL units on Network 1, 2 and 4 respectively. Only types 1, 5, 7 and 8 were found. No AVC supplemental enhancement information or producer reference time was found in this sample. Fragment counts include non-video data. This does not rule out other metadata elsewhere. The direct media probe using the existing client on the idle two-view source still returned an invalid argument and no independent clock evidence. Network 3 retains its [earlier assessment](camera-acceptance.md). No credentials or raw media are included here.

[Setup](../setup/plate.html) and [the reader](../lnpb/cameras.py) now understand registered `webrtc-go2rtc` viewer links ending in `stream.html` or `webrtc.html` even if the separate still URL is missing. They derive a sibling `api/frame.jpeg` with one validated source name, preserving the prefix. A configured still takes priority. No endpoint guessing or automatic import of private cameras. This improves compatibility with viewer-only registrations. It adds **zero newly time-qualified feeds** in the studied arrangements.

Keep timed USB snapshots first and the existing timed stream fallback. Untimed frames may contribute to offline diagnostics, never automatic coverage, clearance or a new live veto. A progressing stream can be old. Missing timing is uncertainty. [Acquisition bounds and replay controls](freshness.md) still apply. The next useful timing evidence is a trustworthy origin clock or bounded source contract covering inactivity, loss and reconnect. An unverified media delay cannot substitute.

## 4. Combined decisions on real image data

The actual multi-view comparator was replayed with every view clear, then with only one view at a time showing the staged part and the others using matched-angle empty controls. This deliberately mixes historical observations to simulate exclusive visibility. It is not simultaneous physical evidence.

- Two all-clear pairs per arrangement matched. On the three-view arrangement, each of three sole occupied views vetoed both pairs (6/6). On the two-view arrangement both sole occupied views vetoed both pairs (4/4). In the single view both occupied pairs localized.
- The broader offline comparison can use all stored images. The live worker would still reject missing acquisition evidence and the maps remain incomplete. There is no majority rule. No real blind spot can be declared covered by this exercise alone.

## 5. Image-boundary challenges

We projected colored shapes onto two saved empty images per angle with independent simulated sensor noise. Reference images came from a different interval. Two horizontal locations per shape were used at each depth. The base coordinate uses the 256-unit rectified crop. Its near boundary is 255. Outside coordinates deliberately extrapolate the crop to test truncation. They are not surveyed physical positions or dimensions.

| Base depth | Tall post | Shallow panel | Horizontal rail | Block | Ring |
| --- | ---: | ---: | ---: | ---: | ---: |
| 248 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 |
| 280 | 12/12 | 0/12 | 0/12 | 12/12 | 12/12 |
| 312 | 12/12 | 0/12 | 0/12 | 6/12 | 0/12 |

Counts are localized changes in the comparator, not detection credit for a qualified system. All other outcomes matched. No quality holds were counted. Five unmodified controls matched directly. The overhead control returned clipped cells requiring complementary evidence. At 312, blocks localized in both tested locations on USB 1, USB 2 and Network 2, and neither location on the other views. The post extended up by 19% of image height and the block by 12%. Results describe these projected shapes only. Where the simulated object fell completely outside the image, there was no signal to classify. The detector's image boundary, a cropped sensor and a physical blind spot are distinct limitations.

## 6. Quantifying a shared blind spot

Run `python -m tests.fixed_views` and `python -m unittest tests.test_fixed_views`. The [experiment](../tests/fixed_views.py) uses the independently developed pinhole projector, generated RGB images and the real calibration and comparison functions. This is a generic, fixed two-camera stress case, not a reconstruction of any printer. Each opposing camera sees three of eight rows across the entire plate width. The union misses 16 of 64 floor cells. Controls use the same noise seeds as occupied cases so only the projected object changes. There are two empty control pairs, not 90 independent empty trials.

We tested two lateral positions and eight row centers, then the exact middle of the shared gap. The two positions use different colors. Part centers are constrained so the whole object fits the bed. The renderer uses simple boxes without realistic material, shadows or refraction. Width, depth and height are fractions of a square plate width. They are test inputs, never cutoffs.

| Part (width × depth × height) | First view | Opposite view | Both detect | Either detects | Both miss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Post .06 × .06 × .32 | 18 | 18 | 18 | 18/18 | 0 |
| Panel .44 × .10 × .015 | 8 | 8 | 0 | 16/18 | 2 |
| Rail .06 × .44 × .035 | 12 | 12 | 6 | 18/18 | 0 |
| Block .22 × .22 × .18 | 16 | 16 | 14 | 18/18 | 0 |
| Open bracket .25 × .18 × .12 | 12 | 12 | 6 | 18/18 | 0 |

All detections localized on the projected plate. A match means a simulated visual miss, never permission to print through the gap. The first 16 panel trials all had evidence somewhere. **Checking cell centers alone missed the failure.** At the exact seam neither view saw the panel. The [regression](../tests/test_fixed_views.py) preserves that counterexample and the tall post at the same center. A follow-up at x = .33 and .67 and y = .48, .50 and .52 yielded six panel misses and six detections per other category. A separate control model with four rows per camera had no gap and both views detected all six per category. This is a comparison of test fixtures, not a proposed physical change. The runtime coverage requirement is unchanged.

## 7. Engineering and critical review

- A missing still was previously filtered out before the viewer adapter could run. Setup and the worker now agree on supported viewer routes. A mock browser check verified a single automatically selected viewer, refusal of duplicate sources and decoding of the derived image. The first mock lacked the setup staging response. Supplying the simulated response exercised the full preview. The test did not contact a printer.
- Initial native testing exposed an incomplete change to the registry recheck after acquisition. Both native stacks and the first browser run timed out on setup. Passed the same origin on both reads, then reran the affected suites. A changing registry still invalidates the result. No changes to release authority, setup actions, dependencies, detection thresholds or parking.
- The first projected fixture had insufficient vertical resolution and failed the existing source-size check. We corrected the test projection before scoring and retained the check. The critical review added the seam and offset challenges. This cycle used a separate renderer, previously unseen placements, a browser fixture and independent test passes by the implementing agent. No independent human study or new live placements.
- Final software regression passed 117 Linux unit tests, the 864-case historical benchmark, both pinned native stacks, workflow, qualification, lifecycle, reliability, installer, updater and both Mainsail runs. The benchmark retains its 96 known optical misses. The browser runs included 31 checks, 13 silent starts and seven one-click recoveries. No routine actions were added. The [previous lighting limitations](acquisition.md#7-detection-review-and-independent-qa) remain open.

## 8. Development plan and qualification proposal

The [lighting audit](robustness.md) recovered two historical comparisons from the overhead view. Its clipped regions, the coverage gaps and the acquisition limits still apply. Keep the existing camera positions and natural park. Separate illumination changes from pose changes by using matched occupied and empty pairs at the same resting position. Include daylight, room lights, sharp shade and the bright band beneath the rail in the offline challenge.

**The next milestone is a camera-only screen of one fixed arrangement without a job.** Prioritize the two-view arrangement. There is no requirement for all printers to qualify. Keep the other two in offline study.

1. Use the normal stationary park and a cold, owner-confirmed empty bed. Record separate reference and empty control pairs on both existing views. Preserve original timing evidence. Keep untimed observations separate from eligible cameras. Do not enroll an unqualified camera to fill a gap.
2. Start with one existing opaque, broad low part near the uncertain front boundary, fully supported in a safe location, then remove it and repeat the empty control. If timing or control quality fails, record the result as inconclusive. A definite visual match on the occupied pair is a miss. No printer actions or permanent calibration are needed for this diagnostic.
3. If informative, repeat at the same location with a tall, narrow part and a rail in both orientations. Test seams, corners, head occlusion and glare, then reserve a new placement and light transition for validation. Record dimensions, angle-specific visibility, combined outcome, misses, uncertainty, latency and false interruptions. The [physical protocol](pilot.md) governs larger samples. These are one-time qualification exercises, never steps in regular printing.
4. For the three-view arrangement, prioritize low profiles in areas lost by the timed view and overhead glare. On the single-view arrangement test the normal park with the greatest obstruction. If the camera cannot distinguish occupied from empty there, leave that arrangement unqualified.

**Proposal for owner review only.** Add a volume-based challenge alongside the existing grid assessment. For every connected gap and every expected resting position, use calibrated common coordinates and conservative projection uncertainty to find the largest completely hidden object in each relevant orientation. Include openings, low sheets and narrow upright parts, not just bounding boxes. Challenge predicted weak locations with real specimens including low contrast. Require trustworthy timing for every contributing camera and measured category-level reliability with uncertainty and empty interruptions reported separately. Any unresolved pose or plausible hidden substantial print fails the proposal. The simulated panel demonstrates why a successful post or an average score cannot justify an exception.

The evidence supports adding this challenge to evaluation. It does **not** establish equivalent protection for accepting incomplete coverage. No alternative authorization rule is active. Keep all 64 cells, existing freshness and independent approval until an equivalent method is demonstrated and explicitly approved. Physical ≥99% detection and uninterrupted printing remain unverified.
