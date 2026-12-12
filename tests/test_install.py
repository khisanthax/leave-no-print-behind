import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.manage import (
    PROJECT,
    UPDATE_BASE,
    discover,
    manage,
    moon_config,
    replace_file,
    restart,
    restore_services,
)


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
        self.fallback.write_text("[server]\n[job_queue]\njob_transition_gcode:\n")
        self.original = {p: p.read_bytes() for p in (self.printer, self.moon, self.fallback)}
        self.args = SimpleNamespace(action="install", klipper=self.root/"klipper", data=self.root/"data",
                                    worker_python=Path(sys.executable), disable_queue_preamble=False,
                                    moonraker=self.root/"moonraker", no_restart=False, no_updater=False,
                                    remove_extra=True)

    def run_manage(self):
        with contextlib.redirect_stdout(io.StringIO()):
            manage(self.args)

    def assert_original(self):
        for path, original in self.original.items():
            self.assertEqual(path.read_bytes(), original)
        self.assertFalse(os.path.lexists(self.extras/"leave_no_print_behind"))
        self.assertFalse(os.path.lexists(self.components/"lnpb_setup.py"))
        self.assertFalse(list(self.cfg.glob("lnpb*")))

    def simulate_services(self):
        self.sock = self.root/"data/comms/moonraker.sock"
        self.sock.parent.mkdir()
        self.sock.touch()
        self.guard = False
        self.setup = False
        self.queue = ""
        self.restarts = []
        self.pid = 42
        self.state = "ready"
        self.drop_klipper = False
        self.stuck_guard = False

        def rpc(path, method, params=None):
            if method == "server.info":
                return {"klippy_state": self.state, "components": ["lnpb_setup"] if self.setup else []}
            if method == "printer.objects.query":
                return {"status": {"print_stats": {"state": "standby"},
                                   "leave_no_print_behind": {"version": "fixture", "profile": "original"}}}
            if method == "printer.objects.list":
                return {"objects": ["leave_no_print_behind"] if self.guard else []}
            if method == "server.config":
                return {"config": {"job_queue": {"job_transition_gcode": self.queue}}}
            if method == "machine.system_info":
                return {"system_info": {"instance_ids": {"klipper": "klipper-2"},
                                        "available_services": ["klipper-2"]}}
            if method == "printer.info":
                return {"process_id": self.pid}
            if method == "server.restart":
                self.restarts.append("moonraker")
                options = moon_config(self.moon)
                self.setup = options.has_section("lnpb_setup")
                self.queue = options.get("job_queue", "job_transition_gcode", fallback="").strip()
                self.fallback.write_text("# rewritten by Moonraker\n")
                os.utime(self.sock)
                return
            if method == "machine.services.restart":
                self.restarts.append(params["service"])
                if self.drop_klipper:
                    self.drop_klipper = False
                    self.state = "disconnected"
                    raise OSError("Klipper restart failed")
                self.state = "ready"
                self.pid += 1
                self.guard = self.stuck_guard or "[include lnpb.cfg]" in self.printer.read_text()
                return
            self.fail("Unexpected method " + method)

        for context in (patch("scripts.manage.rpc", side_effect=rpc), patch("scripts.manage.time.sleep")):
            self.addCleanup(context.stop)
            context.start()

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
        self.assert_original()

    def test_restart_rejection_and_automatic_rollback(self):
        self.simulate_services()
        with patch("scripts.manage.restart", side_effect=ValueError("Restart rejected")), \
                self.assertRaisesRegex(ValueError, "Restart rejected.*restored and verified"):
            self.run_manage()
        self.assert_original()

    def test_disconnected_klipper_recovery_uses_original_service(self):
        self.simulate_services()
        self.drop_klipper = True
        with self.assertRaisesRegex(ValueError, "Klipper restart failed.*restored and verified"):
            self.run_manage()
        self.assertEqual(self.state, "ready")
        self.assertEqual(self.restarts[:3], ["moonraker", "klipper-2", "klipper-2"])
        self.assert_original()

    def test_lost_moonraker_listener_uses_reported_active_systemd_unit(self):
        system = {"provider": "systemd_dbus", "instance_ids": {"moonraker": "moonraker-2", "klipper": "klipper-2"},
                  "service_state": {"moonraker-2": {"active_state": "active"}}}
        with patch("scripts.manage.rpc", side_effect=[FileNotFoundError(), {"klippy_state": "ready"}]), \
                patch("scripts.manage.subprocess.run") as run, patch("scripts.manage.time.sleep"), \
                patch("scripts.manage.idle"), patch("scripts.manage.restart"), \
                patch("scripts.manage.service_state", return_value={"state": "ready"}):
            restore_services(self.root/"sim.sock", {"state": "ready"}, system)
        run.assert_called_once_with(["systemctl", "--no-ask-password", "restart", "moonraker-2.service"],
                                    check=True, timeout=30)

    def test_failed_readiness_restores_effective_queue_and_services(self):
        self.simulate_services()
        self.queue = "M104 S55"
        self.moon.write_text("[server]\n[job_queue]\njob_transition_gcode: M104 S55\n")
        self.original[self.moon] = self.moon.read_bytes()
        self.args.disable_queue_preamble = True
        with patch("scripts.manage.doctor", side_effect=ValueError("Setup unavailable")), \
                self.assertRaisesRegex(ValueError, "Setup unavailable.*restored and verified"):
            self.run_manage()
        self.assert_original()
        self.assertEqual(self.restarts, ["moonraker", "klipper-2"] * 2)
        self.assertEqual(self.queue, "M104 S55")
        self.assertFalse(self.guard or self.setup)

    def test_failed_upgrade_restores_preexisting_guard_and_missing_fallback(self):
        self.run_manage()
        self.fallback.unlink()
        before = {p: p.read_bytes() for p in self.cfg.iterdir()}
        self.simulate_services()
        self.guard = self.setup = True
        with patch("scripts.manage.doctor", side_effect=ValueError("Doctor failed")), \
                self.assertRaisesRegex(ValueError, "Doctor failed.*restored and verified"):
            self.run_manage()
        self.assertTrue(self.guard and self.setup)
        self.assertEqual({p: p.read_bytes() for p in self.cfg.iterdir()}, before)

    def test_rollback_retries_one_failed_write(self):
        self.simulate_services()
        attempts = []
        def transient(path, content):
            if path == self.printer and content == self.original[path]:
                attempts.append(path)
                if len(attempts) == 1:
                    raise OSError("Transient storage failure")
            replace_file(path, content)
        with patch("scripts.manage.replace_file", side_effect=transient), \
                patch("scripts.manage.doctor", side_effect=ValueError("Readiness failure")), \
                self.assertRaisesRegex(ValueError, "Readiness failure.*restored and verified"):
            self.run_manage()
        self.assertEqual(len(attempts), 2)
        self.assert_original()

    def test_incomplete_rollback_reports_original_failure_and_recovery_failure(self):
        self.simulate_services()
        self.stuck_guard = True
        with patch("scripts.manage.doctor", side_effect=ValueError("Readiness failure")), \
                self.assertRaisesRegex(ValueError, "Readiness failure.*rollback incomplete.*did not recover"):
            self.run_manage()
        self.assert_original()
        self.assertTrue(self.guard)
        self.assertFalse(self.setup)

    def test_dependencies_restored_when_pip_fails(self):
        project = self.root/"project"
        shutil.copytree(PROJECT/"config", project/"config")
        self.args.worker_python = None
        self.args.no_updater = True
        worker = project/".venv"
        def prepare(cmd, **kwargs):
            worker.mkdir(exist_ok=True)
            (worker/"state").write_text("partially upgraded")
            if "pip" in cmd:
                raise OSError("Dependency failure")
        with patch("scripts.manage.PROJECT", project), patch("scripts.manage.subprocess.run", side_effect=prepare):
            with self.assertRaisesRegex(OSError, "Dependency failure"):
                self.run_manage()
            self.assertFalse(worker.exists())
            worker.mkdir()
            (worker/"state").write_text("original")
            with self.assertRaisesRegex(OSError, "Dependency failure"):
                self.run_manage()
            self.assertEqual((worker/"state").read_text(), "original")
            self.assertFalse(list(project.glob(".lnpb-worker-*")))
            self.assert_original()

    def test_offline_preamble_in_main_and_fallback_needs_consent(self):
        for path in (self.moon, self.fallback):
            original = self.original[path]
            path.write_text("[job_queue]\njob_transition_gcode =\n    M104 S55\n")
            with self.assertRaisesRegex(ValueError, "--disable-queue-preamble"):
                self.run_manage()
            self.assertIn("M104 S55", path.read_text())
            path.write_bytes(original)
            self.assert_original()

    def test_offline_include_order_and_explicit_preamble_consent(self):
        includes = self.cfg/"conf.d"
        includes.mkdir()
        (includes/"queue.conf").write_text("[job_queue]\njob_transition_gcode: M104 S55\n")
        (includes/"options.cfg").write_text("[include *.conf]\n")
        self.moon.write_text("[server]\n[include conf.d/options.cfg] # nested\n")
        before = self.moon.read_bytes()
        with self.assertRaisesRegex(ValueError, "--disable-queue-preamble"):
            self.run_manage()
        self.args.disable_queue_preamble = True
        self.run_manage()
        self.args.disable_queue_preamble = False
        self.run_manage()
        self.assertFalse(moon_config(self.moon)["job_queue"]["job_transition_gcode"])
        self.args.action = "uninstall"
        self.run_manage()
        self.assertEqual(self.moon.read_bytes(), before)
        self.assertEqual(moon_config(self.moon)["job_queue"]["job_transition_gcode"], "M104 S55")

    def test_offline_nested_include_uses_moonraker_symlink_directory(self):
        shared = self.root/"shared"
        shared.mkdir()
        template = shared/"template.conf"
        template.write_text("[include queue.conf]\n")
        link = self.cfg/template.name
        link.symlink_to(template)
        (shared/"queue.conf").write_text("[job_queue]\njob_transition_gcode:\n")
        (self.cfg/"queue.conf").write_text("[job_queue]\njob_transition_gcode: EXISTING_PREP\n")
        # Relative includes and glob matches retain the directory of the link.
        for path, pattern in ((self.moon, link.name), (self.fallback, self.cfg/"temp*.conf")):
            with self.subTest(path=path.name):
                path.write_text(f"[server]\n[include {pattern}]\n")
                before = path.read_bytes()
                with self.assertRaisesRegex(ValueError, "--disable-queue-preamble"):
                    self.run_manage()
                self.assertEqual(path.read_bytes(), before)
                path.write_bytes(self.original[path])
                self.assert_original()
        # Moonraker resolves a literal absolute include before it selects the file.
        self.moon.write_text(f"[server]\n[include {link}]\n")
        self.assertEqual(moon_config(self.moon)["job_queue"]["job_transition_gcode"], "")
        self.run_manage()

    def test_offline_escaped_include_and_queue_value(self):
        self.moon.write_text("[server]\n[include queue \\#1.conf] ; active\n")
        (self.cfg/"queue #1.conf").write_text("[job_queue]\njob_transition_gcode: M118 \\#1 \\; OK # note\n")
        (self.cfg/"queue \\#1.conf").write_text("[job_queue]\njob_transition_gcode:\n")
        with self.assertRaisesRegex(ValueError, "--disable-queue-preamble"):
            self.run_manage()
        self.assertEqual(moon_config(self.moon)["job_queue"]["job_transition_gcode"], "M118 #1 ; OK")

    def test_offline_repeated_include_through_hard_link(self):
        self.moon.write_text("[server]\n[include queue.conf]\n[include alias.conf]\n")
        (self.cfg/"queue.conf").write_text("[job_queue]\njob_transition_gcode:\n")
        os.link(self.cfg/"queue.conf", self.cfg/"alias.conf")
        with self.assertRaisesRegex(ValueError, "Repeated Moonraker include"):
            self.run_manage()

    def test_offline_preamble_added_during_worker_setup_needs_consent(self):
        self.moon.write_text("[server]\n[include queue.conf]\n")
        self.original[self.moon] = self.moon.read_bytes()
        queue = self.cfg/"queue.conf"
        queue.write_text("[job_queue]\njob_transition_gcode:\n")
        changed = "[job_queue]\njob_transition_gcode: EXISTING_PREP\n"
        with patch("scripts.manage.subprocess.run", side_effect=lambda *a, **kw: queue.write_text(changed)):
            with self.assertRaisesRegex(ValueError, "--disable-queue-preamble"):
                self.run_manage()
        self.assertEqual(queue.read_text(), changed)
        self.assert_original()

    def test_flattened_backup_does_not_reactivate_guard_on_uninstall(self):
        self.moon.write_text("[server]\n[job_queue]\njob_transition_gcode: M104 S55\n")
        self.args.disable_queue_preamble = True
        self.run_manage()
        self.fallback.write_text("[server]\n[job_queue]\njob_transition_gcode =\n[lnpb_setup]\n")
        self.run_manage()
        self.args.action = "uninstall"
        self.run_manage()
        self.assertEqual(self.fallback.read_bytes(), self.moon.read_bytes())
        self.assertEqual(moon_config(self.fallback)["job_queue"]["job_transition_gcode"], "M104 S55")

    def test_offline_update_manager_and_legacy_missing_base(self):
        project = self.root/"project"
        shutil.copytree(PROJECT/"config", project/"config")
        self.args.worker_python = project/".venv/bin/python"
        generated = "[update_manager leave-no-print-behind]\ntype: git_repo\n"
        output = self.cfg/"lnpb-update.conf"
        with patch("scripts.manage.PROJECT", project), patch("scripts.manage.subprocess.run"), \
                patch("scripts.manage.update_config", return_value=generated):
            self.run_manage()
            self.assertEqual(output.read_bytes(), UPDATE_BASE + generated.encode())
            output.write_text(generated)
            self.run_manage()
            self.assertEqual(output.read_bytes(), UPDATE_BASE + generated.encode())
            self.assertTrue(any(p.read_text() == generated for p in
                                (self.root/"data/lnpb").glob("backup-*/lnpb-update.conf")))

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
