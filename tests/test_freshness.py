"""Controlled camera transport. No printer or real camera is contacted."""
import io
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import numpy as np
from PIL import Image

from lnpb import cameras, vision, worker


def jpeg(seed):
    buf = io.BytesIO()
    samples = np.random.default_rng(seed).integers(90, 130, (256, 256, 3), dtype=np.uint8)
    Image.fromarray(samples).save(buf, "JPEG")
    return buf.getvalue()


def part(data, age, now, *, online=True):
    timing = ""
    if age is not None:
        timing = (f"X-UStreamer-Online: {int(online)}\r\n"
                  f"X-UStreamer-Grab-Time: {now-age}\r\n"
                  f"X-UStreamer-Send-Time: {now}\r\n")
    return (f"--cam\r\nContent-Type: image/jpeg\r\nContent-Length: {len(data)}\r\n"
            f"X-Timestamp: {now}\r\n{timing}\r\n").encode() + data + b"\r\n"


class Transport(unittest.TestCase):
    camera = dict(name="camera", snapshot_url="/snapshot", stream_url="/stream")
    spec = dict(corners=[[0, 0], [1, 0], [1, 1], [0, 1]])

    @classmethod
    def setUpClass(cls):
        class Source(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200)
                stream = self.path.startswith("/stream?extra_headers=1&lnpb=")
                self.send_header("Content-Type", "multipart/x-mixed-replace;boundary=cam"
                                 if stream else "image/jpeg")
                if not stream and hasattr(cls, "snapshot_age"):
                    self.send_header("Transfer-Encoding", "chunked")
                    self.send_header("X-UStreamer-Online", "true")
                    self.send_header("X-Timestamp", str(time.time()))
                    self.send_header("X-UStreamer-Grab-Timestamp", str(500-cls.snapshot_age))
                    self.send_header("X-UStreamer-Send-Timestamp", "500")
                    self.end_headers()
                    data = cls.frames[0]
                    self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n0\r\n\r\n")
                    return
                self.end_headers()
                if stream:
                    self.wfile.write(cls.responses.pop(0))
                else:
                    self.wfile.write(cls.frames[0])

        cls.frames = [jpeg(i) for i in range(6)]
        server = ThreadingHTTPServer(("127.0.0.1", 0), Source)
        cls.addClassCleanup(server.server_close)
        cls.origin = "http://127.0.0.1:%d" % server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.shutdown)

    def setUp(self):
        type(self).responses = []
        self.now = time.time()

    def send(self, *ages):
        self.responses.append(b"".join(part(self.frames[i], age, self.now)
                                       for i, age in enumerate(ages)))

    def read(self):
        return cameras.snapshot(self.camera, self.origin, self.spec, self.now-.25)

    def test_normal_and_idle_queue(self):
        for ages in ((.1, .06), (28800, 60, 4, .6, .08)):
            with self.subTest(ages=ages):
                self.send(*ages)
                image, _, wall, route = self.read()
                self.assertAlmostEqual(self.now-wall, ages[-1], places=4)
                self.assertEqual(image.tobytes(), Image.open(io.BytesIO(self.frames[len(ages)-1])).tobytes())
                self.assertTrue(route.endswith("/stream?extra_headers=1"))

    def test_delayed_replay_and_drain_limit(self):
        for ages in ((50, 45, 40, 35, 30), (6, 5, 4, 3, 2, .01), (1, .9, .8, .7, .6)):
            self.send(*ages)
            with self.assertRaises(ValueError):
                self.read()

    def test_untimed_live_and_replay_are_indistinguishable(self):
        # Same visible sequence and arrival schedule, different hidden origin
        # times. Server timestamps below are send times only.
        observations = []
        for delay in (.07, 3600):
            captures = [self.now - .2 + i*.05 - delay for i in range(5)]
            sequence = b"".join(part(self.frames[i], None, self.now - .2 + i*.05)
                                for i in range(len(captures)))
            observations.append(sequence)
            self.responses.append(sequence)
            with self.assertRaisesRegex(ValueError, "capture timing"):
                self.read()
            self.assertEqual(captures[-1] < self.now-.25, delay == 3600)
        self.assertEqual(*observations)
        # Changing pixels would pass the separate anti-freeze check.
        vision.verify_live(*(np.asarray(Image.open(io.BytesIO(b))) for b in self.frames[3:5]))

    def test_bad_timing_between_old_and_new_is_terminal(self):
        for bad in (None, -.1):
            self.send(90, 8, bad, .04)
            with self.assertRaisesRegex(ValueError, "capture timing"):
                self.read()

    def test_paired_recovery_uses_only_qualified_frames(self):
        self.send(28800, 90, .14)
        self.send(60, 1, .7, .05)
        with patch("lnpb.worker.time.sleep"):
            view = worker.capture_view((self.camera, self.spec), self.origin, self.now-.25,
                                       "inspect", [{"camera": self.spec}])
        vision.verify_live(*(bed[worker.projection(self.spec)] for bed in view.bed))
        self.assertIn("stream", view.identity)
        self.assertLessEqual(view.deadline - time.monotonic(), 1.96)
        self.assertGreater(view.deadline, time.monotonic())

    def test_disconnect_offline_reconnect(self):
        self.responses.append(part(self.frames[0], 10, self.now) + b"--cam\r\nCont")
        with self.assertRaises(OSError):
            self.read()
        self.responses.append(part(self.frames[0], 10, self.now) +
                              part(self.frames[1], .08, self.now, online=False) +
                              part(self.frames[2], .04, self.now))
        with self.assertRaises(cameras.CameraOffline):
            self.read()
        self.send(120, 30, .03)
        self.assertAlmostEqual(self.read()[2], self.now-.03, places=4)

    def test_frozen_pixels_with_advancing_clocks(self):
        for age in (.12, .04):
            self.send(10, age)
        with patch("lnpb.worker.time.sleep"):
            view = worker.capture_view((self.camera, self.spec), self.origin, self.now-.25,
                                       "inspect", [{"camera": self.spec}])
        with self.assertRaisesRegex(ValueError, "Frozen"):
            vision.verify_live(*(bed[worker.projection(self.spec)] for bed in view.bed))

    def test_idle_cache_cannot_hide_a_finished_print(self):
        # A long-idle empty plate followed by a new, occupied view.
        empty = self.frames[0]
        occupied = Image.open(io.BytesIO(empty)).convert("RGB")
        occupied.paste((35, 60, 105), (85, 65, 179, 210))
        encoded = io.BytesIO()
        occupied.save(encoded, "JPEG")
        current = encoded.getvalue()
        self.responses.append(part(empty, 94.936, self.now) +
                              part(empty, .730, self.now) +
                              part(current, .091, self.now) +
                              part(empty, .060, self.now))
        image, _, wall, _ = self.read()
        self.assertAlmostEqual(wall, self.now-.091, places=4)
        self.assertEqual(image.tobytes(), Image.open(io.BytesIO(current)).tobytes())

    def test_timed_chunked_snapshot_precedes_stream(self):
        # A proxy may reframe a timed snapshot without a Content-Length.
        cls = type(self)
        cls.snapshot_age = .08
        self.addCleanup(delattr, cls, "snapshot_age")
        image, _, _, route = self.read()
        self.assertIsNone(route)
        self.assertEqual(image.size, (256, 256))
        cls.snapshot_age = 12
        self.send(90, .04)
        with self.assertRaisesRegex(cameras.BufferedFrame, "stale"):
            self.read()
        self.assertEqual(len(self.responses), 1)

    def test_worker_explains_stale_camera(self):
        self.send(80, 60, 50, 40, 30)
        with self.assertRaisesRegex(ValueError, "camera .*stale"):
            worker.capture_view((self.camera, self.spec), self.origin, self.now-.25,
                                "inspect", [{"camera": self.spec}])

    def test_slow_drain_cannot_extend_inspection(self):
        self.send(90, 10, .04)
        with patch("lnpb.cameras.time.monotonic", side_effect=[1, 4, 5, 6]):
            with self.assertRaises(ValueError):
                self.read()
