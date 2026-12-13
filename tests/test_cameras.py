"""Timing contracts sampled from older JPEG servers and multipart feeds."""

import io
import time
import unittest
from email.message import Message
from unittest.mock import patch

from PIL import Image

from lnpb import cameras, worker


class Timing(unittest.TestCase):
    origin = "http://localhost"
    camera = dict(name="test", snapshot_url="/cam/?action=snapshot", stream_url="/cam/?action=stream")

    def setUp(self):
        self.now = time.time()
        self.old = {"x-ustreamer-online": "true", "x-timestamp": self.now,
                    "x-ustreamer-grab-timestamp": "123.456", "x-ustreamer-send-timestamp": "123.551"}
        image = io.BytesIO()
        Image.new("RGB", (24, 24)).save(image, "JPEG")
        self.jpeg = image.getvalue() + b"\0"*5

    def test_legacy_capture(self):
        capture, wall = cameras.stamp(self.old, "auto", self.now-.25)
        self.assertEqual(capture, 123.456)
        self.assertAlmostEqual(wall, self.now-.095, places=4)
        for key, value in (("X-UStreamer-Grab-Begin-Timestamp", "123.456"),
                           ("X-Timestamp", self.now), ("x-timestamp", self.now+1.5),
                           ("x-ustreamer-grab-timestamp", "121"), ("x-ustreamer-online", "false"),
                           ("x-ustreamer-grab-timestamp", "nan"), ("x-ustreamer-send-timestamp", "123")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                cameras.stamp({**self.old, key: value}, "auto", self.now-.25)

    def part(self, grab="123.456"):
        return (f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(self.jpeg)}\r\n"
                f"X-Timestamp: {self.now}\r\nX-UStreamer-Online: true\r\n"
                f"X-UStreamer-Grab-Time: {grab}\r\nX-UStreamer-Send-Time: 123.551\r\n\r\n"
                ).encode()+self.jpeg+b"\r\n"

    def stream(self, part):
        response = io.BytesIO(self.part("100")+part)
        response.headers = Message()
        response.headers["Content-Type"] = "multipart/x-mixed-replace;boundary=frame"
        return response

    def test_stream_never_trusts_buffer_or_outer_reply(self):
        for part in (self.part()[:-20], b"--fra", b"--frame\r\nConten"):
            with self.assertRaises(OSError):
                cameras.stream_frame(self.stream(part), self.now-.25)
        for part in (self.part("100"), self.part().replace(b"X-Timestamp", b"Date"),
                     self.part().replace(b"--frame", b"--wrong"), self.part("NaN"),
                     self.part().replace(b"true", b"false"), self.part().replace(b"Length", b"bad")):
            with self.subTest(size=len(part)), self.assertRaises(ValueError):
                cameras.stream_frame(self.stream(part), self.now-.25)

    def test_dequeue_time_cannot_replace_or_contradict_device_time(self):
        begin = "x-ustreamer-grab-begin-timestamp"
        end = "x-ustreamer-grab-end-timestamp"
        current = dict(self.old)
        current[begin] = current.pop("x-ustreamer-grab-timestamp")
        current[end] = "123.499"
        grab, wall = cameras.stamp(current, "auto", self.now-.25)
        self.assertEqual(grab, 123.456)
        self.assertAlmostEqual(wall, self.now-.095, places=4)
        for fields in ({**current, end: "123.100"}, {**current, end: "123.555"},
                       {**current, begin: "100"}, {**current, end: "nan"},
                       {**current, "x-ustreamer-grab-end-time": "123.499"},
                       {**self.old, end: "123.499"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                cameras.stamp(fields, "auto", self.now-.25)

    def test_native_stream_and_explicit_extra_headers(self):
        part = self.part().replace(b"X-UStreamer-Grab-Time",
                                   b"X-UStreamer-Grab-End-Time: 123.499\r\nX-UStreamer-Grab-Begin-Time")
        for still, feed, route in (
                ("/cam/snapshot", "/cam/stream", "/cam/stream?extra_headers=1"),
                ("/cam/snapshot", "/cam/stream?extra_headers=yes", "/cam/stream?extra_headers=yes"),
                ("/?action=snapshot", "/?action=stream&extra_headers=1", "/?action=stream&extra_headers=1")):
            with self.subTest(feed=feed), patch.object(cameras, "build_opener") as build:
                reply = io.BytesIO(self.jpeg)
                reply.headers = {}
                build.return_value.open.side_effect = [reply, self.stream(part)]
                cam = dict(snapshot_url=still, stream_url=feed)
                image, grab, _, source = cameras.snapshot(cam, self.origin, {}, self.now-.25)
                self.assertEqual((image.size, grab, source), ((24, 24), 123.456, self.origin+route))
        for invalid in (part.replace(b"123.499", b"123.100"), part.replace(b"123.456", b"100.456"),
                        part.replace(b"X-UStreamer-Grab-Begin-Time", b"X-Unknown-Grab-Begin-Time")):
            with self.assertRaises(ValueError):
                cameras.stream_frame(self.stream(invalid), self.now-.25)

    def test_native_stream_requires_exact_registered_counterpart(self):
        for feed in ("/cam2/stream", "/cam/stream?src=other", "//elsewhere/cam/stream",
                     "/cam/stream?extra_headers=1&extra_headers=0", "/cam/?action=stream"):
            cam = dict(snapshot_url="/cam/snapshot", stream_url=feed)
            target = cameras.snapshot_target(cam, self.origin)
            with self.subTest(feed=feed):
                self.assertIsNone(cameras.stream_target(cam, self.origin, target))
        cam = dict(snapshot_url="/cam/snapshot?src=other", stream_url="/cam/stream")
        target = cameras.snapshot_target(cam, self.origin)
        self.assertIsNone(cameras.stream_target(cam, self.origin, target))

    def test_fallback_only_for_same_registered_action(self):
        with patch.object(cameras, "build_opener") as build:
            get = build.return_value.open
            reply = io.BytesIO(self.jpeg)
            reply.headers = {"X-Timestamp": self.now}
            get.side_effect = [reply, self.stream(self.part())]
            image, capture, _, route = cameras.snapshot(self.camera, self.origin, {}, self.now-.25)
            self.assertEqual(route, self.origin+"/cam/?action=stream&extra_headers=1")
            self.assertEqual((image.size, capture), ((24, 24), 123.456))
            self.assertIn("action=stream&extra_headers=1", get.call_args.args[0].full_url)
            for url in ("/other/?action=stream", "//elsewhere/cam/?action=stream", ""):
                target = cameras.snapshot_target(self.camera, self.origin)
                self.assertIsNone(cameras.stream_target(dict(stream_url=url), self.origin, target))
            reply = io.BytesIO(self.jpeg)
            reply.headers = dict(self.old, **{"x-ustreamer-grab-timestamp": "90"})
            get.side_effect = [reply]
            with self.assertRaisesRegex(ValueError, "stale"):
                cameras.snapshot(self.camera, self.origin, {}, self.now-.25)

    def test_go2rtc_preview_and_untimed_hold(self):
        cam = dict(service="webrtc-go2rtc", snapshot_url="/video/webrtc.html?src=front+view")
        self.assertEqual(cameras.snapshot_target(cam, self.origin).geturl(),
                         self.origin+"/video/api/frame.jpeg?src=front+view")
        for name in ("rtsp://elsewhere", "a&src=b", ""):
            with self.assertRaises(ValueError):
                cameras.snapshot_target(dict(cam, snapshot_url="/webrtc.html?src="+name), self.origin)
        with self.assertRaisesRegex(ValueError, "timing"):
            cameras.stamp({"X-Timestamp": self.now}, "auto", self.now-.25)

    def test_both_clocks_must_advance(self):
        image = Image.new("RGB", (48, 48))
        for grab, wall in ((123, self.now), (124, self.now-.05)):
            pair = [(image, 123, self.now-.05, None), (image, grab, wall, None)]
            with patch.object(cameras, "snapshot", side_effect=pair), patch("lnpb.worker.time.sleep"), \
                    self.assertRaisesRegex(ValueError, "clock"):
                worker.capture_view((self.camera, {}), self.origin, self.now-.25, "completed", [])

    def test_clock_skew_cannot_cancel_delay_or_change_clock_type(self):
        skew = dict(self.old, **{"x-timestamp": self.now+1.5, "x-ustreamer-grab-timestamp": 122.051})
        with self.assertRaisesRegex(ValueError, "clock"):
            cameras.stamp(skew, "auto", self.now-.1)
        with self.assertRaisesRegex(ValueError, "Mixed"):
            cameras.stamp(dict(self.old, **{"x-ustreamer-grab-time": "110"}), "auto", self.now-.1)
        del self.old["x-ustreamer-online"]
        for clock, now in (("unix", self.now), ("host_monotonic", time.monotonic())):
            with self.assertRaisesRegex(ValueError, "ustreamer"):
                cameras.stamp(dict(self.old, **{"x-timestamp": now}), clock, self.now-.1)

    def test_source_binding(self):
        def pair(first, last):
            image = Image.new("RGB", (24, 24))
            values = [(image, 123, self.now-.05, first), (image, 124, self.now, last)]
            with patch.object(cameras, "snapshot", side_effect=values), patch("lnpb.worker.time.sleep"):
                return worker.capture_view((self.camera, {}), self.origin, self.now-.25, "completed", [])
        with self.assertRaisesRegex(ValueError, "source"):
            pair(None, "feed")
        self.assertNotIn("stream", pair(None, None).identity)
        self.assertNotEqual(pair("feed", "feed").identity, pair("alternate", "alternate").identity)

    def test_fixed_go2rtc_viewer_without_still(self):
        origin = self.origin
        cam = dict(name="fixed", enabled=True, uid="u", service="webrtc-go2rtc")
        for viewer in ("stream.html", "webrtc.html"):
            link = "/proxy/"+viewer+"?src=side+view&mode=webrtc"
            for fields in (dict(stream_url=link), dict(snapshot_url=link)):
                entry = dict(cam, **fields)
                worker.select([entry], {"fixed": {}}, self.origin)
                expected = origin+"/proxy/api/frame.jpeg?src=side+view"
                self.assertEqual(cameras.snapshot_target(entry, origin).geturl(), expected)
                with patch.object(cameras, "build_opener") as build:
                    replies = [io.BytesIO(self.jpeg) for _ in range(2)]
                    for reply in replies:
                        reply.headers = {}
                    build.return_value.open.side_effect = replies
                    image, capture, wall, route = cameras.snapshot(entry, origin, {}, self.now, preview=True)
                    self.assertEqual((image.size, capture, wall, route), ((24, 24), None, None, None))
                    with self.assertRaisesRegex(ValueError, "capture timing"):
                        cameras.snapshot(entry, origin, {}, self.now)

    def test_viewer_cannot_replace_existing_still_or_select_arbitrary_source(self):
        cam = dict(name="fixed", enabled=True, uid="u", service="webrtc-go2rtc",
                   stream_url="/stream.html?src=side")
        existing = dict(cam, snapshot_url="/still.jpg")
        self.assertEqual(cameras.snapshot_target(existing, self.origin).path, "/still.jpg")
        for fields in (dict(service="mjpegstreamer"), dict(stream_url="/stream.mp4?src=x"),
                       dict(stream_url="/stream.html?src=a&src=b"),
                       dict(stream_url="/stream.html?src=rtsp://bad"),
                       dict(stream_url="http://name@invalid/stream.html?src=a")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                worker.select([dict(cam, **fields)], {"fixed": {}}, self.origin)
