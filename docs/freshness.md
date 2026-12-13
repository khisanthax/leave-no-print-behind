# How fresh is a newly opened camera stream?

2026-12-12 · Review against `5d605aa`. This is camera evidence and a transport simulation. No deployed inspection, live fault injection or physical qualification occurred.

The [follow-up investigation](acquisition.md) separates camera capture, encoding, retention and proxy transit and identifies the first screening candidate.

## Decision

A frame can arrive quickly and still show the bed before a completed print appeared. An ordinary delay is harmless if the selected observations are recent enough. A fixed number of discarded frames, typical latency or a steady frame rate cannot establish an upper bound on their own.

Keep automatic timing and the approved freshness limits. The [reader](../lnpb/cameras.py) now handles multiple buffered frames on a registered timed MJPEG fallback. It discards the initial part as before, then examines at most four candidates. Only a candidate with valid timing that identifies it as old can be skipped. The first qualifying candidate wins. This prevents searching past a valid occupied frame for a more convenient picture. Advancing through a backlog must finish within two seconds of starting the multipart reader. This is an acceptance limit, not an interrupt for a blocked socket read. The transport timeout and worker watchdog still apply. The ordinary second-part path retains its original limits.

The existing 8 MiB per-part limit applies to all five parts. Closing the response releases the connection. There is no idle polling, new service, extra user choice, change of camera identity, fallback around a stale timed snapshot or retry of an obstruction. Missing, contradictory, future or offline timing on a candidate cannot be drained past. The existing single whole-attempt retry still applies to eligible temporary failures.

## Read-only observations

| Source and condition | Evidence at the camera host |
| --- | --- |
| Timed MJPEG, initial connection | First JPEG received in 22 ms, estimated age 21,186 ms. Next age 138 ms. Remaining eight ages 94–99 ms. |
| Same route, client reopened after 0.6 seconds | First age 730 ms. Second 139 ms. Remaining eight 96–98 ms. All ten payloads differed on each connection and capture time advanced. |
| Later contact after inactivity | First received in 33 ms, age 94,936 ms. Following ages 91, 94, 93 and 90 ms. The parser replay at host receipt times rejected the first as stale and the multipart reader selected the second. The replay used recorded timing with synthetic JPEG bodies. |
| Existing go2rtc fragmented MP4, opened twice | First media arrived in 1.752 s and 0.312 s respectively. Each connection delivered 18 distinct media payloads with all 17 decode-time steps advancing. No producer reference time was found. Two initial fragments arrived in the same millisecond on one run. |

Ages above use device grab, server send, wall send and host receipt. They rely on the existing timing contract. The old first image is evidence of buffering, not proof of the exact duration of camera inactivity. Only the client connection was closed. No sensor was unplugged or restarted. Prior [camera observations](lighting.md) also found four MP4 routes without verified acquisition timing. These feeds may be live. Freshness remains unknown. Private routes, imagery and raw logs are excluded.

## Controlled challenges

Run `python -m unittest tests.test_freshness tests.test_cameras`. The [loopback camera](../tests/test_freshness.py) uses a local HTTP server, generated JPEGs and controlled timing. The prior reader stopped at the second old image in both the simulated long-idle and reconnection tests. The updated reader passed both.

- Normal delivery selected a 60 ms frame. After an eight-hour simulated idle, the queue contained ages 60 s, 4 s, 600 ms and 80 ms after the initial discard. Only the last qualified. The 600 ms image predated this inspection.
- A truncated transfer and an explicit offline report failed. A new connection with buffered data then selected a current frame. An all-old queue, a current frame beyond the drain limit, excessive drain time and missing or inconsistent metadata did not clear.
- A recovered pair retained source binding and a deadline derived from the later observation. Frozen decoded bed pixels failed despite advancing clocks.
- Five different images with identical delivery metadata can represent either a live sequence or an hour-old recording re-served at the original pace. The test constructs the same wire bytes under both source histories. Changing pixels pass the freeze test in either case. The reader declines both without acquisition evidence. This is a counterexample to freshness inferred from progression, not evidence of replay by a particular camera.

## Can a source qualify without an exact timestamp?

Yes in principle. An audited source could guarantee a maximum acquisition age at a causally identified event. For example, if a direct service guarantees capture no earlier than request receipt minus a bound B, the local request start minus B is a conservative lower bound. It must include camera buffering, encoder, relay, cache and reconnect behavior. Client receive time alone is insufficient. For a persistent stream this argument needs a new trustworthy bound for each selected observation.

Require that lower bound to be at least inspection start minus the existing 100 ms tolerance and retain the two-second expiry from the earliest possible capture. Demonstrate distinct, ordered acquisitions and retain pixel, coverage, geometry and dispatch checks. A guarantee based on a queue length also needs a maximum inter-capture interval and invalidation on a stalled or disconnected source. Neither a sample maximum nor a media counter supplies that contract here.

**Owner decision.** No policy change is needed for the timed drain. To accept an unbounded source would require explicit approval to trade verified acquisition for inferred activity. We recommend against that trade. Even a long wait could replay an earlier empty bed. The proposed next qualification is to verify a per-source worst-case bound through cold start, idle, backlog, failure and reconnect against an independent clock. Do not enable automatic clearance on these four views pending that evidence. A wider age window alone cannot solve unknown age.
