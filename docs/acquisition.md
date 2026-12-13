# Camera acquisition and first physical screen

13 December 2026 · Baseline [0c4df37](https://github.com/khisanthax/leave-no-print-behind/commit/0c4df37adce11122347fe3a2d224cacaa50c8701) · [Previous measurements](freshness.md) · [Acceptance trace](regions.md)

**Decision.** A registered timed JPEG snapshot is the simplest working route. One arrangement is suitable for a limited camera-only screen. None of the observed arrangements has demonstrated both trustworthy timing and complete physical coverage. Remain in observe mode. No deployment, live disruption, motion, calibration approval or change to protections.

## 1. Owner objective and baseline

A finished part can stay on the bed for hours. A fraction of a second spent waiting for a current view is acceptable. The dangerous case is an old view of an empty plate, particularly across a job boundary. The reverse error, a stale view of a removed print, would unnecessarily interrupt the next job. Test both the acquisition decision and the message presented to an operator. An untimed moving stream has unknown age. A failed acquisition does not count as part detection.

## 2. Where the old frame waited

Both USB routes reported uStreamer 6.36 under Crowsnest with hardware JPEG, no optional slowdown flag, and no idle stream clients during the sampled state checks. Capture counters remained at 15 and 23–24 frames per second with zero queued stream FPS. The numbers are observations at the endpoints, not continuous sensor instrumentation. We compared the registered proxy with the existing direct loopback HTTP service on each host. Only camera requests, version and read-only state/configuration checks were used.

| Anonymous route | First direct stream age | Grab to encode end | Encode end to send | Send to receipt | Next two ages |
| --- | ---: | ---: | ---: | ---: | ---: |
| USB 1 | 3,219 ms | 69 ms | 3,126 ms | 24 ms | 140, 96 ms |
| USB 2 | 86,586 ms | 37 ms | 86,543 ms | 6 ms | 43, 47 ms |

The second result localizes almost the entire wait **after encoding and before HTTP send**, even without a reverse proxy. On reconnect through the proxy after a short idle, first ages were 2,140 and 2,072 ms. Subsequent ages were 139/78 and 49/90 ms. Timing uses the camera service's grab, encode-end and send fields plus host receipt time, with rounding. The original 94,936 ms first frame lacked a separately retained stage breakdown. Its exact idle duration is unknown. Its timing is consistent with the directly reproduced behavior.

The [6.36 capture and JPEG loop](https://github.com/pikvm/ustreamer/blob/v6.36/src/ustreamer/stream.c) checks for demand before updating JPEG output. Without a client, sink or pending snapshot, it can keep capturing while skipping JPEG publication. The [HTTP implementation](https://github.com/pikvm/ustreamer/blob/v6.36/src/ustreamer/http/server.c) retains the exposed image. A new stream client sets `need_first_frame`, so the service can send that image before the next update. The [optional slowdown](https://github.com/pikvm/ustreamer/blob/v6.36/src/ustreamer/options.c) is separate. No evidence here requires a sensor suspension, encoder stall, long FIFO or proxy cache to explain the delay. Version strings and observed behavior agree with upstream. Installed binaries were not rebuilt or compared byte for byte.

## 3. Ordinary operation

A snapshot increments the pending snapshot count. The service normally waits for a new JPEG, but can also respond after a timeout. Keep the online and acquisition checks. Direct snapshots measured 100 and 55 ms old. The first proxy probe incorrectly required a Content-Length. Both proxies delivered chunked responses. Reading the framed bodies confirmed complete JPEGs with timing and ages of 102/100 and 46/54 ms respectively. The production reader already handles chunked snapshots.

The [reader](../lnpb/cameras.py) therefore prefers the registered snapshot. Only when the required metadata is absent and a corresponding registered MJPEG route is available does it try the stream. It discards the first image, skips a bounded number of individually verified old candidates and keeps the first qualified observation. A stale timed snapshot cannot be bypassed. The normal path needs no new settings, background connection, manual timestamp handling or extra confirmation.

## 4. Six-view comparison

Labels are local to this report. No physical maps, device names, endpoints, credentials or camera images are published. Earlier MP4 results include a supplemental feed absent from the current Moonraker list.

| View | Evidence | Best available use |
| --- | --- | --- |
| USB 1 | Timed snapshot and MJPEG. Bed extends past the near and side boundaries. | Automatic timing works. Partial screen only. |
| USB 2 | Timed snapshot and MJPEG. Stable wide view of the central surface and park. Near boundary cropped. | First choice for a limited screen. Verify a wider field before qualification. |
| Network 1 | JPEG and MP4. Two measured snapshot requests took 0.564 and 1.004 s. A later resting position placed hardware across much of the image. | Existing JPEG preview only. Timing and visibility unresolved. |
| Network 2 | JPEG and MP4. Requests took 1.569 and 1.937 s. This angle included the diagnostic wall shadow. | Existing JPEG preview only. |
| Network 3 | Supplemental overhead view. Prior JPEG and MP4, glare and partial obstruction. No independent acquisition clock established. | Existing private preview. Not automatically selectable through the tested registry. |
| Network 4 | Viewer adapter yielded JPEG in 0.454 and 0.560 s. MP4 also available. Opposite angle still cuts the near surface. | Existing adapted preview only. |

Network times measure **request duration**, never capture age. The three registered network sources reported go2rtc 1.10.0 with RTSP producers. The supplemental server version was not independently verified. Two JPEG requests per registered source had no capture headers. The tested still routes did not request the optional duration cache. The [keyframe handler](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/internal/mjpeg/mjpeg.go) otherwise attaches a consumer and waits for image data. This avoids the explicit still cache but supplies no bound on earlier camera or relay delays.

## 5. Alternative transports and critical review

- **MJPEG.** The three registered network tests returned text rather than multipart JPEG. Earlier probes also found no usable multipart frames on the fourth. The [writer](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/pkg/mjpeg/writer.go) provides no acquisition clock.
- **MP4.** Two client connections per registered source yielded seven media fragments each. One initially had no consumers and then delivered seven fragments in about 2 ms after the first arrived. This shows burst delivery. It does not date the content or prove the same retention mechanism as uStreamer. No producer reference box appeared. The [muxer](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/pkg/mp4/muxer.go) derives durations from media timestamps. Draining to steady cadence cannot exclude a delayed source.
- **RTSP.** A direct source could remove relay delay. A bounded read-only FFprobe attempt on one unused producer failed with an invalid argument and yielded no direct age measurement. Private connection information stayed on its host. No direct client was tried on sources with other consumers. The [relay](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/pkg/rtsp/consumer.go) can repacketize media. [RTP and RTCP](https://www.rfc-editor.org/rfc/rfc3550#section-5.1) support mapping a sampling clock to a reference clock. A trusted origin mapping, known clock error and a bound through restart would be needed here. No such mapping was verified.
- **WebRTC.** The [signaling path](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/internal/webrtc/webrtc.go) creates another consumer of the registered stream. Low latency, a connected peer or local playout time cannot certify capture. This was a source review. No interactive peer was negotiated or new service added.
- **Inactivity and recovery.** Observed idle and client reconnection are distinct from a sensor outage. [Upstream producer reconnection](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/internal/streams/producer.go) can replace a connection. No maximum stale age after that transition was established. Network camera overlays, when present, were not independently synchronized. No live camera was unplugged, frozen or restarted.

An alternative to exact timestamps is a documented guarantee that an observation cannot predate a local event by more than a known interval, including any queued data. Use the earliest possible capture for expiry and require two distinct ordered observations across the same source. The [bound analysis](freshness.md) gives the conditions. No observed untimed source met them. We recommend preserving the current 100 ms inspection tolerance and two-second age limit. Increasing the window or trusting activity alone could clear a recorded empty plate. Any such policy change requires owner approval.

## 6. Transport implementation and recovery

Both pinned native stacks exposed a regression in `0c4df37`. The stale frame was blocked, but the worker's exception filter exposed the class name `BufferedFrame` instead of the reason. The protocol tests checked the exception before that boundary. The [worker](../lnpb/worker.py) now permits the precise internal stale-frame explanation while still filtering other exception classes and transport details. The decision and maximum age are unchanged.

[Loopback tests](../tests/test_freshness.py) now also exercise a chunked timed snapshot with a registered stream alternative, a stale snapshot with a good stream waiting, and an old empty bed followed by an occupied frame. A synthetic 94.936 s old empty image and a 730 ms pre-inspection empty image precede a 91 ms occupied image and another empty one. The reader selected the occupied image. This tests selection, not image detection. An eight-hour simulated idle, a truncated connection, offline report, reconnect, advancing clocks with frozen pixels, a paced replay counterexample and an overlong queue remain separate controls. All 21 camera and timing tests passed.

## 7. Detection review and independent QA

The private replay verified hashes for 143 stored images across six sets. These are reused observations. The automatic region still accepted both wall-shadow pairs. The other four changed pairs from that interval and all six from the later changed interval held. No change to the structural mask was justified. The bed remains primary and higher silhouettes remain eligible.

| Evidence | Results |
| --- | --- |
| Owner-staged parts | Both open shapes and the one bulky object localized again across their available angles. One disturbed post-removal pair required the existing replacement. Three placements, no new independent physical sample. |
| Empty and uncertain results | Main lighting transition and subsequent interval each matched 12/12. Earlier intervals matched only 10/12 and 2/12. One angle needed complementary coverage. Historical differences include plate texture, weak contours and structure. There is no reliable attribution of all holds to lighting. |
| New projected locations and colors | Dark ring, colored tower, contrasting rail and pale block each localized in 6/6 views. A perfectly constant broad panel returned frozen in all six views. Six inconclusive outcomes, zero detection credit. |
| Panel follow-up | At the same position, with independent simulated sensor noise (2 levels standard deviation), muted red, pale and dark panels each localized in 6/6 views. Corresponding unmodified pairs matched subject to complementary visibility. Do not weaken the freeze check to improve a synthetic score. |
| Separate renderer, previously unused variant 17 | 24/24 empty controls matched. Posts, rails, wide panels, blocks and crescents each localized 24/24. All four head, four plate and four gantry displacements held. Four outside-background changes matched. Two of four chips were missed. |
| Published lighting panels repeated | Seed 0 matched 23/24 empty controls with one disturbed pair. This leaves 23/24 credited in each substantial category. Seed 4 matched 24/24 empty, localized 23/24 bulky with one disturbance, and 24/24 in each other category. No stable false alarms in these panels. |

On USB 1 an earlier reference triggered texture loss, a local difference and a weak contour. In a diagnostic horizontal offset sweep of high-frequency detail, similarity rose from 0.857 to 0.918 at one projected pixel. The immediate repeat peaked at zero offset (0.939). The later post-removal reference against that same earlier control also peaked at zero (0.851). This suggests a small relative change, without establishing whether the plate, camera, projection or highlights caused it. No alignment was applied to inspection. Shifting the image to force a match could hide actual displacement.

The separate renderer came from prior independent QA. This cycle used separate engineering and critical-review passes by the implementing agent, with no new human validation. The sensor-noise panel is a follow-up experiment, not a held-out result.

## 8. Native regression and user experience

- 113 Linux unit tests and all 864 recorded synthetic decisions passed, including the historical 96 optical misses. Preserving a known miss in the benchmark does not count as detection.
- Both [pinned native stacks](testing.md) passed after the stale-message fix. The initial runs timed out waiting for the useful reason. Rechecks, queue transitions, worker loss, cancellation, recovery and original-file dispatch were exercised with simulated hardware. Workflow, qualification, reliability and local Moonraker Update Manager update/rollback passed.
- The initial installer and both UI runs could not create a disposable environment because the default lab interpreter lacked ensurepip. Rerunning with the existing venv-capable interpreter via the documented harness option passed installation, rollback, reinstall, removal and both browser runs. This was a lab adjustment. No live installation took place.
- Mainsail 2.19.0 passed 20 one-camera and 11 two-camera checks. Initial setup used 7 and 19 actions respectively. Two-camera recalibration took 5. Across both runs 13 simulated starts needed zero LNPB actions, seven held examples recovered with one click, and dismissal did not release an occupied file. No new mandatory interaction.
- Five simulated two-camera workers took 1.710–1.931 seconds and peaked at 76,636–79,036 KiB on this lab machine. This does not establish printer-host performance or a live false-alarm rate.

## 9. Qualification decision

**Ready for a limited camera-only screen on USB 2. Full qualification is blocked by framing.** Its current view omits part of the near edge. The opposing network view also crops the surface and lacks verified timing. A recent snapshot shows small light-colored marks of unknown origin. Do not label it empty without confirmation. Both USB views crop part of the plate. The supplemental overhead image also has glare. The earlier provisional outlines covered 36/64 cells in each arrangement. That was an intentionally restricted analysis area, not a measurement that exactly 28 physical cells are invisible. Re-labeling those crops as full beds would be invalid.

1. For a diagnostic screen only, use the existing camera, normal stationary park and a cold, owner-confirmed clear bed. Record two timed snapshots and compare a second empty pair.
2. Use one existing substantial, opaque bracket with an upright face near the center. Take a paired observation, then after removal collect another empty control. A localized occupied change plus matching empty controls passes only the visible-area screen. Keep disturbances, timing failures and any extra actions separate.
3. Before full qualification, obtain owner approval for a wider view on this single timed camera if needed. Verify all four boundaries, hardware visibility, glare and all 64 cells at that position. Any changed framing invalidates comparisons to the old view. Repeat with a separate placement across a normal lighting change and after overnight inactivity. Use the [category and acceptance plan](pilot.md). No other printer must pass first.

No autonomous release, promotion or job test follows. Physical reliability of at least 99% remains unproven for every substantial category.
