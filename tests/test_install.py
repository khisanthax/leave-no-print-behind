import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.manage import discover, manage, replace_file, restart


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.extras = self.root/"klipper/klippy/extras"
        self.extras.mkdir(parents=True)
        (self.extras/"virtual_sdcard.py").touch()
        self.components = self.root/"moonraker/moonraker/components"
        self.components.mkdir(parents=True)
        (self.components/"application.py").touch()
        self.cfg = self.root/"data/config"
        self.cfg.mkdir(parents=True)
        self.printer, self.moon = self.cfg/"printer.cfg", self.cfg/"moonraker.conf"
        self.printer.write_bytes(b"[printer]\r\n#*# <---------------------- SAVE_CONFIG ---------------------->\r\n")
        self.moon.write_text("[server]\n")
        self.fallback = self.cfg/".moonraker.conf.bkp"
        self.fallback.write_text("[server]\n[job_queue]\njob_transition_gcode: M104 S55\n")
        self.original = {p: p.read_bytes() for p in (self.printer, self.moon, self.fallback)}
        self.args = SimpleNamespace(action="install", klipper=self.root/"klipper", data=self.root/"data",
                                    worker_python=Path(sys.executable), disable_queue_preamble=False,
                                    moonraker=self.root/"moonraker", no_restart=False, no_updater=False,
                                    remove_extra=True)

    def run_manage(self):
        with contextlib.redirect_stdout(io.StringIO()):
            manage(self.args)

    def test_repeat_uninstall_and_fallback(self):
        self.run_manage()
        self.run_manage()
        self.assertEqual(self.moon.read_text().count("include lnpb-queue"), 1)
        self.assertLess(self.printer.read_text().index("include"), self.printer.read_text().index("#*#"))
        self.assertIn("include lnpb-queue", self.fallback.read_text())
        self.assertEqual(len(list((self.root/"data/lnpb").glob("backup-*"))), 1)
        self.args.action = "uninstall"
        self.run_manage()
        self.run_manage()
        for path, before in self.original.items():
            self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.extras/"leave_no_print_behind").is_symlink())
        self.assertFalse((self.components/"lnpb_setup.py").is_symlink())
        self.assertTrue((self.cfg/"lnpb.json").exists())

    def test_preexisting_extra_and_invalid_config(self):
        (self.extras/"leave_no_print_behind").mkdir()
        with self.assertRaises(ValueError):
            self.run_manage()
        (self.extras/"leave_no_print_behind").rmdir()
        (self.cfg/"lnpb.cfg").write_text("# empty extra activation\n")
        with self.assertRaises(ValueError):
            self.run_manage()
        self.assertEqual(self.printer.read_bytes(), self.original[self.printer])

    def test_partial_write_rollback(self):
        def fail_on_moon(path, content):
            if path == self.moon:
                raise OSError("Simulated write failure")
            replace_file(path, content)
        with patch("scripts.manage.replace_file", side_effect=fail_on_moon), self.assertRaises(OSError):
            self.run_manage()
        for path, original in self.original.items():
            self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.extras/"leave_no_print_behind").exists())

    def test_ambiguous_instance(self):
        for name in ("left_data", "right_data"):
            (self.root/name).symlink_to(self.root/"data")
        self.args.data = None
        with patch("scripts.manage.Path.home", return_value=self.root), self.assertRaisesRegex(ValueError, "--data"):
            discover(self.args)

    def test_busy_and_queue_preamble(self):
        (self.root/"data/comms").mkdir()
        (self.root/"data/comms/moonraker.sock").touch()
        ready = {"klippy_state": "ready"}
        for state in ("printing", "paused", "standby"):
            stats = {"status": {"print_stats": {"state": state}}}
            queue = {"config": {"job_queue": {"job_transition_gcode": "M104 S55"}}}
            with patch("scripts.manage.rpc", side_effect=[ready, stats, queue]), self.assertRaises(ValueError):
                self.run_manage()
            self.assertEqual(self.printer.read_bytes(), self.original[self.printer])

    def test_service_restart_uses_instance_id_and_waits_for_new_process(self):
        sock = self.root/"sim.sock"
        sock.touch()
        calls, pids = [], iter([21, 21, 32])
        def rpc(path, method, params=None):
            calls.append((method, params))
            if method == "server.restart":
                import os
                os.utime(sock, (10, 10))
            if method == "printer.info":
                return {"process_id": next(pids)}
            return {"klippy_state": "ready", "config": {"job_queue": {"job_transition_gcode": ""}},
                    "status": {"print_stats": {"state": "standby"}},
                    "system_info": {"instance_ids": {"klipper": "klipper-2"},
                                    "available_services": ["klipper-2"]}}
        with patch("scripts.manage.rpc", side_effect=rpc):
            restart(sock)
        self.assertIn(("machine.services.restart", {"service": "klipper-2"}), calls)
        self.assertEqual(calls.count(("printer.info", None)), 3)
