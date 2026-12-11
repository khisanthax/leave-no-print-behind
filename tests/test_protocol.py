import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from lnpb.cameras import rpc, stamp
from lnpb.gate import Gate
from lnpb.settings import plate_config
from lnpb.worker import run


class ProtocolTests(unittest.TestCase):
    def test_socket_notifications_and_fragmented_reply(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as server:
            path = str(Path(tmp)/"moon.sock")
            server.bind(path)
            server.listen(1)
            def respond():
                conn, _ = server.accept()
                with conn:
                    conn.recv(4096)
                    conn.sendall(b'{"jsonrpc":"2.0","method":"notify_status_update"}\x03{"id":')
                    conn.sendall(b'1,"result":{"ok":true}}\x03')
            thread = threading.Thread(target=respond)
            thread.start()
            self.assertEqual(rpc(path, "server.info"), {"ok": True})
            thread.join(2)

    def test_capture_clocks(self):
        now = time.time()
        for clock, value in (("unix", now), ("host_monotonic", time.monotonic())):
            _, wall = stamp({"X-Timestamp": str(value)}, clock, now-.2)
            self.assertAlmostEqual(wall, now, places=2)
        mono = time.monotonic()
        meta = {"X-UStreamer-Online": "true", "X-UStreamer-Grab-Begin-Timestamp": mono-.04,
                "X-UStreamer-Send-Timestamp": mono, "X-Timestamp": now}
        capture, wall = stamp(meta, "ustreamer", now-.2)
        self.assertEqual(capture, mono-.04)
        self.assertAlmostEqual(wall, now-.04, places=3)
        for k, v in (("X-UStreamer-Online", "false"), ("X-Timestamp", now-15),
                     ("X-UStreamer-Grab-Begin-Timestamp", mono-10), ("X-Timestamp", "NaN"),
                     ("X-UStreamer-Send-Timestamp", "inf"), ("X-Timestamp", now+4)):
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                stamp(dict(meta, **{k: v}), "ustreamer", now-.2)
        with self.assertRaises(ValueError):
            stamp(meta, "unix", now-.2)
        with self.assertRaises(ValueError):
            stamp({}, "unix", now)

    def test_config_requires_a_full_quad(self):
        for corners in ([], [[0, 0], [1, 1], [1, 0], [0, 1]],
                        [[0, 0], [1, 0], [1, .001], [0, .001]],
                        [[0, 0], [1, 0], [1, float("nan")], [0, 1]]):
            doc = {"version": 1, "profiles": {"a": {"cameras": {"b": {"corners": corners}}}}}
            with patch("lnpb.settings.read_json", return_value=doc), self.assertRaises(ValueError):
                plate_config(None, "a")

    def test_mixed_worker_versions_hold(self):
        with self.assertRaisesRegex(ValueError, "versions differ"):
            run({"release": "different"}, None)

    def test_expired_confirmation_consumed(self):
        gate = object.__new__(Gate)
        gate.job, gate.ticket = {"phase": "held"}, "a"
        gate.confirmation = ("a", "b", time.monotonic()-1)
        class Command(dict):
            error = ValueError
        with self.assertRaisesRegex(ValueError, "expired"):
            gate.cmd_CONFIRM(Command(JOB="a", CODE="b"))
        self.assertIsNone(gate.confirmation)
