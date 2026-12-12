import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from lnpb.cameras import rpc, stamp
from lnpb.gate import Gate
from lnpb.settings import atomic_json, config_digest, file_id, plate_config, read_json
from lnpb.worker import run


class ProtocolTests(unittest.TestCase):
    def test_legacy_full_frame_approval_does_not_promote_changed_region(self):
        with tempfile.TemporaryDirectory() as tmp:
            gate = object.__new__(Gate)
            gate.data = Path(tmp)
            gate.profile, gate.origin = "plate", "http://localhost"
            gate.settings_file = gate.data/"settings.json"
            gate.profiles = gate.data/"lnpb.json"
            gate.config_key = None
            views = {"Top": {"corners": [[0, 0], [1, 0], [1, 1], [0, 1]]}}
            atomic_json(gate.profiles, {"version": 1, "profiles": {"plate": {"cameras": views}}})
            gate._reference().write_bytes(b"existing full-frame archive")
            record = dict(revision="old", approved="old", positions=1, blind=[],
                          config=config_digest(views, gate.origin), file=list(file_id(gate._reference().stat())))
            gate.settings = dict(profile="plate", calibrations=dict(plate=record))
            self.assertEqual(gate._calibration()["arrangements"], [views])
            self.assertFalse(gate._automatic())
            gate._idle = lambda: None
            gate.cmd_QUALIFY({"REVISION": "old", "CONFIRM": "PILOT_APPROVED"})
            self.assertTrue(gate._automatic())
            gate.settings["calibrations"]["plate"] = dict(record, positions=2)
            self.assertFalse(gate._automatic())

    def test_failed_calibration_commit_restores_exact_previous_decision(self):
        # Exercise actual filesystem identities, including ctime on link/rename.
        with tempfile.TemporaryDirectory() as tmp:
            gate = object.__new__(Gate)
            gate.data = Path(tmp)
            gate.profile, gate.origin = "plate", "http://localhost"
            gate.settings = {"profile": gate.profile, "parks": {}}
            gate.settings_file = gate.data/"settings.json"
            gate.profiles = gate.data/"lnpb.json"
            gate.setup = gate.config_key = None
            view = {"corners": [[0, 0], [1, 0], [1, 1], [0, 1]]}
            original = {"version": 1, "profiles": {"plate": {"cameras": {"Bed": view}}}}
            atomic_json(gate.profiles, original)
            stage = gate.data/"stage"
            stage.mkdir()
            work = {"guided": None, "pose": ([0, 0, 0], 1)}
            (stage/"reference.npz").write_bytes(b"initial")
            gate._save_calibration(work, stage, {"positions": 1, "digest": "first",
                                                 "arrangements": [{"Bed": view}]})
            gate.settings["calibrations"]["plate"]["approved"] = "first"
            gate._persist(gate.settings)
            self.assertTrue(gate._automatic())

            def fail_once(target, value):
                record = value.get("calibrations", {}).get("plate", {})
                if target == gate.settings_file and record.get("revision") == "second":
                    raise OSError("Injected settings write failure")
                atomic_json(target, value)

            for restored in (False, True):
                if restored:
                    gate._reference().write_bytes(b"unapproved")
                with self.subTest(restored=restored), patch("lnpb.gate.atomic_json", fail_once):
                    work["guided"] = {"version": 1, "profiles": {"plate": {"cameras": {"Side": view}}}}
                    atomic_json(stage/"profiles.json", work["guided"])
                    (stage/"reference.npz").write_bytes(b"proposed")
                    with self.assertRaisesRegex(OSError, "Injected"):
                        gate._save_calibration(work, stage, {"positions": 1, "digest": "second",
                                                             "arrangements": [{"Side": view}]})
                    self.assertEqual(read_json(gate.profiles), original)
                    self.assertEqual(gate._reference().read_bytes(), b"unapproved" if restored else b"initial")
                    self.assertEqual(gate._automatic(), not restored)
                    gate.settings = read_json(gate.settings_file)
                    self.assertEqual(gate._automatic(), not restored)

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
