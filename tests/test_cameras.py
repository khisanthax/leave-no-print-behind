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
        for part in (self.part("100"), self.part()[:-20], self.part().replace(b"X-Timestamp", b"Date"),
                     self.part().replace(b"--frame", b"--wrong"), self.part("NaN"),
                     self.part().replace(b"true", b"false"), self.part().replace(b"Length", b"bad")):
            with self.subTest(size=len(part)), self.assertRaises(ValueError):
                cameras.stream_frame(self.stream(part), self.now-.25)

    def test_fallback_only_for_same_registered_action(self):
        with patch.object(cameras, "build_opener") as build:
            get = build.return_value.open
            reply = io.BytesIO(self.jpeg)
            reply.headers = {"X-Timestamp": self.now}
            get.side_effect = [reply, self.stream(self.part())]
            image, capture, _ = cameras.snapshot(self.camera, self.origin, {}, self.now-.25)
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
            pair = [(image, 123, self.now-.05), (image, grab, wall)]
            with patch.object(cameras, "snapshot", side_effect=pair), patch("lnpb.worker.time.sleep"), \
                    self.assertRaisesRegex(ValueError, "clock"):
                worker.capture_view((self.camera, {}), self.origin, self.now-.25, "completed", [])
