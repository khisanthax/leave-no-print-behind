"""Klipper-side admission, persistence and Mainsail controls. No motion commands."""

import contextlib
import fcntl
import json
import logging
import math
import os
import secrets
import stat
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import RELEASE
from .settings import (
    atomic_json,
    blind_cells,
    config_digest,
    file_id,
    plate_config,
    profile_name,
    read_json,
    remove_journal,
    validate_views,
)

START_COMMANDS = {"SDCARD_PRINT_FILE", "M23", "M24", "M26"}
CONTROLS = ("PAUSE", "RESUME", "CANCEL_PRINT", "M25", "SDCARD_RESET_FILE")


class Settling(ValueError):
    pass


def display(value):
    return " ".join(str(value).replace("|", " ").split())[:240]


class Gate:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.sd = self.printer.load_object(config, "virtual_sdcard")
        self.pause_resume = self.printer.load_object(config, "pause_resume")
        if not config.has_section("gcode_macro RESPOND"):
            self.printer.load_object(config, "respond")
        self.print_stats = self.sd.print_stats
        self.project = Path(__file__).resolve().parent.parent
        cfg = Path(self.printer.get_start_args()["config_file"]).resolve().parent
        data = cfg.parent
        self.data = Path(config.get("data_dir", str(data/"lnpb"))).expanduser()
        self.profiles = Path(config.get("profiles", str(cfg/"lnpb.json"))).expanduser()
        self.python = config.get("worker_python", str(self.project/".venv/bin/python"))
        self.socket = config.get("moonraker_socket", str(data/"comms/moonraker.sock"))
        self.origin = config.get("webcam_origin", "http://127.0.0.1")
        # Consume legacy options so old configs load. Names and coordinates
        # confer no clearance authority.
        config.get("pose_tolerance", None)
        config.get("automatic_profiles", "")
        self.config_key = None
        self.recapturing = False
        self.completed = config.getboolean("capture_completed", False)
        self.data.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.data_lock = None
        self.settings_file = self.data/"settings.json"
        self.journal = self.data/"pending.json"
        self.settings = (read_json(self.settings_file) if self.settings_file.exists()
                         else {"profile": "default", "parks": {}})
        self.profile = profile_name(self.settings["profile"])
        self.job = self.selected = self.admitted = self.work = self.confirmation = None
        self.ticket = self.reason = ""
        self.prompt_open = False
        self.notice = None
        self.setup = None
        self.original = {}
        self.ready = False
        self.canceled_hold = False
        for cmd in ("STATUS", "CAMERAS", "PROFILE", "SAVE_PARK", "CALIBRATE", "PREVIEW",
                    "RECHECK", "CANCEL", "OPTIONS", "OVERRIDE", "CONFIRM", "KEEP", "COMPLETED",
                    "SETUP", "QUALIFY"):
            handler = getattr(self, "cmd_" + cmd)
            self.gcode.register_command("LNPB_" + cmd, handler, desc=handler.__doc__)
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("klippy:shutdown", self._stop)
        self.printer.register_event_handler("klippy:disconnect", self._disconnect)
        self.printer.register_event_handler("idle_timeout:idle", self._idle_transition)

    def _idle_transition(self, *args):
        # M84 can advance the motion clock without any change in the scene.
        # Discard the entire in-flight attempt. Never accept its stale pose.
        if self.setup:
            now = self.reactor.monotonic()
            current = list(self.toolhead.get_status(now)["position"][:3])
            if current == self.setup["pose"][0]:
                self.setup["pose"] = (current, self.toolhead.check_busy(now)[0])
        if self.work and self.work["action"] in ("inspect", "calibrate"):
            self.work["idle_transition"] = True

    def _ready(self):
        self.data_lock = (self.data/"instance.lock").open("a")
        try:
            fcntl.flock(self.data_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another Klipper instance is using this LNPB data directory")
        self.toolhead = self.printer.lookup_object("toolhead")
        # Both supported Klipper readers signal completion through print_stats
        # before returning to the reactor. Retire the dispatch record here,
        # independently of the delayed optional photo.
        complete = self.print_stats.note_complete
        def note_complete():
            complete()
            if self.admitted and not self.job and self.sd.current_file is None:
                try:
                    remove_journal(self.journal)
                except OSError:
                    logging.exception("LNPB will retry completed journal cleanup")
        self.print_stats.note_complete = note_complete
        for section, macro in self.printer.lookup_objects("gcode_macro"):
            if section == "gcode_macro":
                continue
            if macro.alias in START_COMMANDS or str(macro.rename_existing).upper() in START_COMMANDS:
                raise ValueError("LNPB requires stock virtual SD start/select/seek commands")
        for name in ("_load_file", "_reset_file", "do_resume", "is_active"):
            if not callable(getattr(self.sd, name, None)):
                raise ValueError("Incompatible virtual SD implementation")
        for name in sorted(START_COMMANDS.union(CONTROLS)):
            original = self.gcode.register_command(name, None)
            if original is None:
                raise ValueError("Missing required G-code command " + name)
            self.original[name] = original
            self.gcode.register_command(name, self._command)
        for name in ("PRINT_START", "START_PRINT"):
            original = self.gcode.register_command(name, None)
            if original is not None:
                self.original[name] = original
                self.gcode.register_command(name, self._start_macro)
        self.ready = True
        if self.journal.exists():
            job = read_json(self.journal)
            if job["phase"] not in ("held", "dispatching") or not isinstance(job["name"], str):
                raise ValueError("Invalid pending job journal. Inspect the saved file")
            self._hold(job, "Recovered a held request. Inspect the bed before rechecking"
                       if job["phase"] == "held" else
                       "Start was interrupted. Inspect the printer, cancel this record and resubmit")

    def _stop(self, *args):
        self.ready = False
        self.confirmation = None
        self._abort_work()

    def _disconnect(self):
        self._stop()
        if self.data_lock is not None:
            self.data_lock.close()

    def _persist(self, new):
        atomic_json(self.settings_file, new)
        self.settings = new
        self.profile = new["profile"]

    def _pose(self):
        # Detect motion during the evidence window, including an excursion
        # back to the same point. No homing flag or absolute position veto.
        now = self.reactor.monotonic()
        last, estimated, empty = self.toolhead.check_busy(now)
        if not empty or not math.isfinite(estimated-last) or estimated-last < 0.35:
            raise Settling("Machine is moving or settling")
        return list(self.toolhead.get_status(now)["position"][:3]), last

    def _setup_pose(self):
        # Only setup may wait in the initiating command. Yield to Klipper's
        # reactor and bound the wait for an idle routine to finish settling.
        end = self.reactor.monotonic() + 1.5
        while self.ready:
            try:
                return self._pose()
            except Settling:
                now = self.reactor.monotonic()
                if now >= end:
                    raise
                self.reactor.pause(now + .08)
        raise ValueError("Printer left ready state")

    def _resolve(self, name):
        root = Path(self.sd.sdcard_dirname).resolve()
        rel = Path(name.lstrip("/"))
        if (".." in rel.parts or rel.is_absolute() or not rel.name
                or any(ord(c) < 32 for c in name) or rel.suffix.lower() not in (".gcode", ".g", ".gco")):
            raise ValueError("Invalid virtual SD filename")
        path = root/rel
        if not path.is_file():
            matches = [n for n, _ in self.sd.get_file_list(check_subdirs=True)
                       if n.casefold() == str(rel).casefold()]
            if len(matches) != 1:
                raise ValueError("Requested file is missing or ambiguous")
            rel = Path(matches[0])
            path = root/rel
        path.resolve().relative_to(root)
        st = path.stat()
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("Expected a regular virtual SD file")
        return {"name": str(rel), "identity": list(file_id(st)), "phase": "held"}

    def _hold(self, job, reason=None):
        self.job = job
        self.selected = self.confirmation = None
        self.ticket = secrets.token_hex(6)
        # An idle native reader retains the last completed file's 100%.
        # Reset only its counters. Dispatch the normal reset event at admission.
        if self.sd.current_file is None:
            self.sd.file_position = self.sd.file_size = 0
        self.print_stats.set_current_file(job["name"])
        self.print_stats.note_start()
        self.print_stats.note_pause()
        self.reason = "Inspecting the plate"
        if reason:
            self._say(reason)

    def _calibration(self):
        record = self.settings.get("calibrations", {}).get(self.profile)
        if not record:
            return {}
        try:
            # A restored or substituted file cannot inherit authority just by
            # retaining the profile name. The worker also hashes the exact bytes.
            if list(file_id(self._reference().stat())) != record["file"]:
                return {}
            key = (self.profile, file_id(self.profiles.stat()))
            if key != self.config_key:
                specs = plate_config(self.profiles, self.profile)
                self.config_views = specs
                self.config_hash = config_digest(specs, self.origin)
                self.config_key = key
            if record["config"] == self.config_hash:
                if "arrangements" not in record:
                    # The old shared map is unambiguous only for one position.
                    if record["positions"] != 1:
                        return {}
                    # A previous full-frame pilot did not qualify the new
                    # region. Keep its pixels and map available for review.
                    return dict(record, arrangements=[self.config_views], gaps=[record["blind"]], approved=None)
                return record
        except (ValueError, OSError, KeyError, TypeError, AttributeError):
            pass
        return {}

    def _reference(self):
        return self.data/("reference-" + self.profile + ".npz")

    def _automatic(self):
        record = self._calibration()
        return bool(record.get("revision") and record.get("approved") == record["revision"]
                    and not record["blind"])

    def _say(self, reason, prompt=True, kind=None):
        self.reason = display(reason)
        self.gcode.respond_info("LNPB " + self.reason)
        if prompt and self.job:
            self.notice = (self.reason, kind)
            self._show_hold()

    def _show_hold(self):
        self.reason, kind = self.notice
        ticket = " JOB=" + self.ticket
        title = "Check the build plate" if kind == "obstruction" else "Build plate inspection"
        lines = ["begin " + title, "text " + display(self.job["name"])]
        if kind == "obstruction":
            lines.append("text Remove anything left on the plate and check the camera view. We’ll look again before starting.")
        else:
            lines.append("text " + self.reason)
        if self.job["phase"] == "held":
            if kind == "observe":
                lines.append("button Inspect for one-job override|LNPB_OVERRIDE" + ticket + "|warning")
                lines.append("footer_button Recheck|LNPB_RECHECK" + ticket)
            else:
                label = "Bed cleared — Resume print" if kind == "obstruction" and self._automatic() else "Recheck"
                lines.append("button " + label + "|LNPB_RECHECK" + ticket + "|primary")
                lines.append("footer_button More options|LNPB_OPTIONS" + ticket)
        if kind == "observe" or self.job["phase"] != "held":
            lines.append("footer_button Cancel job|LNPB_CANCEL" + ticket)
        self._prompt(lines + ["show"])

    def _prompt(self, lines):
        if lines == ["end"] and not self.prompt_open:
            return
        self.prompt_open = lines != ["end"]
        for line in lines:
            self.gcode.respond_raw("// action:prompt_" + line)

    def _reserve(self, job):
        if self.job or self.sd.is_active() or self.print_stats.state in ("paused", "printing"):
            raise ValueError("Another job is active or awaiting clearance")
        if self.work:
            if self.work["action"] == "completed":
                self._abort_work()
            else:
                raise ValueError("Finish the current inspection operation first")
        if self.sd.current_file is not None:
            raise ValueError("Reset the previous virtual SD file before starting another")
        if self._resolve(job["name"])["identity"] != job["identity"]:
            raise ValueError("Selected file changed. Select it again")
        atomic_json(self.journal, job)
        self.canceled_hold = False
        self._hold(job)
        self._check()

    def _command(self, gcmd):
        name = gcmd.get_command()
        try:
            if name == "SDCARD_PRINT_FILE":
                self._reserve(self._resolve(gcmd.get("FILENAME")))
            elif name == "M23":
                if self.job or self.sd.current_file or self.sd.is_active():
                    raise ValueError("Finish or cancel the current job first")
                self.selected = self._resolve(gcmd.get_raw_command_parameters().strip())
                gcmd.respond_info("File selected: " + display(self.selected["name"]))
            elif self.job:
                if name in ("CANCEL_PRINT", "SDCARD_RESET_FILE"):
                    self._cancel()
                elif name in ("M24", "RESUME"):
                    self._check()
                elif name in ("PAUSE", "M25"):
                    self._abort_work()
                    self.confirmation = None
                    self._say("Job remains held")
                else:
                    raise ValueError("Job held. File position is locked")
            elif name in ("M24", "RESUME") and self.selected:
                self._reserve(self.selected)
            elif self.selected and name in ("CANCEL_PRINT", "SDCARD_RESET_FILE"):
                self.selected = None
                self.canceled_hold = True
                self._say("File selection canceled")
            elif self.selected and name in ("M25", "PAUSE"):
                self._say("File is selected and has not started")
            elif (self.canceled_hold and not self.sd.current_file and not self.pause_resume.is_paused
                  and name in ("RESUME", "CANCEL_PRINT")):
                self._say("The request was canceled")
            elif name == "M26":
                if self.selected and gcmd.get_int("S", minval=0) == 0:
                    return
                raise ValueError("Start a new guarded request to replay or recover a file")
            elif name == "M24" or (name == "RESUME" and self.sd.current_file):
                if (not self.sd.current_file or self.sd.current_file is not self.admitted
                        or self.print_stats.state != "paused"):
                    raise ValueError("No admitted paused job to resume")
                self.original[name](gcmd)
            else:
                if name in ("SDCARD_RESET_FILE", "CANCEL_PRINT"):
                    self.selected = None
                self.original[name](gcmd)
        except (ValueError, OSError) as exc:
            raise gcmd.error(display(exc))

    def _start_macro(self, gcmd):
        if (self.job or self.admitted is None or self.sd.current_file is not self.admitted
                or not self.sd.is_cmd_from_sd()):
            raise gcmd.error("Place the print-start macro inside a guarded virtual SD file")
        self.original[gcmd.get_command()](gcmd)

    def _check(self, until=None, restarted=False):
        if self.job["phase"] != "held":
            self._say("Inspect the printer and cancel the interrupted start record")
            return
        if self.work:
            return
        self.confirmation = None
        self.notice = None
        self._prompt(["end"])
        self.reason = "Inspecting the plate"
        try:
            self._launch("inspect")
            self.work["restarted"] = restarted
        except Settling as exc:
            now = self.reactor.monotonic()
            if until is None:
                until = now + 1.5
            if now >= until:
                self._say(exc)
                return
            # Let the printer's own end routine settle. Take no evidence yet.
            pending = {"action": "settle"}
            def retry(eventtime):
                with self.gcode.get_mutex():
                    if self.ready and self.work is pending:
                        self._abort_work()
                        self._check(until, restarted)
                return self.reactor.NEVER
            self.work = pending
            pending["timer"] = self.reactor.register_timer(retry, now + .1)
        except Exception as exc:
            self._say(exc)

    def _cancel(self):
        self._abort_work()
        self.confirmation = None
        remove_journal(self.journal)
        self.print_stats.note_cancel()
        self.job = self.selected = None
        self.canceled_hold = True
        self.ticket = ""
        self._prompt(["end"])
        self._say("Held job canceled")

    def _release(self, work, deadline=None):
        job = self.job
        if not job or job["phase"] != "held" or self.ticket != work["ticket"]:
            raise ValueError("This job is no longer pending")
        if self._resolve(job["name"])["identity"] != job["identity"]:
            raise ValueError("The held file changed. Cancel and resubmit")
        gcmd = self.gcode.create_gcode_command("SDCARD_PRINT_FILE", "SDCARD_PRINT_FILE",
                                                {"FILENAME": job["name"]})
        # Native file selection may yield to the reactor. Verify the opened inode,
        # the pose, the deadline and printer readiness again immediately before resume.
        self.sd._reset_file()
        try:
            self.sd._load_file(gcmd, job["name"], check_subdirs=True)
            descriptor = self.sd.current_file.fileno()
            dispatch = dict(job, phase="dispatching")
            atomic_json(self.journal, dispatch)
            if deadline is not None:
                ref = self.data/("reference-" + self.profile + ".npz")
                if file_id(self.profiles.stat()) != work["signature"] or file_id(ref.stat()) != work["ref"]:
                    raise ValueError("Calibration changed before start")
                if self._pose() != work["pose"] or time.monotonic() > deadline:
                    raise ValueError("Pose changed or clearance expired before start")
            if list(file_id(os.fstat(descriptor))) != job["identity"]:
                raise ValueError("The opened file differs from the held revision")
            if not self.ready or self.printer.is_shutdown():
                raise ValueError("Printer is no longer ready")
            self.sd.do_resume()
        except Exception:
            if not self.sd.is_active():
                self.sd._reset_file()
                atomic_json(self.journal, job)
                self._hold(job, "Could not start the saved job")
            else:
                self.job = dict(job, phase="dispatching")
            raise
        self.admitted = self.sd.current_file
        self.job = self.confirmation = None
        self.ticket = ""
        self._prompt(["end"])
        self.reason = "Released " + display(job["name"])
        admitted = self.admitted
        photo_wait_until = None
        def finished(eventtime):
            nonlocal photo_wait_until
            if self.admitted is not admitted or self.job or not self.ready:
                return self.reactor.NEVER
            if self.sd.is_active() or self.sd.current_file is admitted and self.print_stats.state != "error":
                return eventtime + 0.5
            if self.completed and self.print_stats.state == "complete" and not self.work:
                try:
                    self._launch("completed", quiet=True)
                except ValueError as exc:
                    if str(exc) == "Machine is moving or settling":
                        if photo_wait_until is None:
                            photo_wait_until = eventtime + 3
                        if eventtime < photo_wait_until:
                            return eventtime + 0.25
                    logging.info("LNPB completed photo skipped: %s", exc)
                except OSError as exc:
                    logging.info("LNPB completed photo skipped: %s", exc)
            self.admitted = None
            remove_journal(self.journal)
            return self.reactor.NEVER
        self._watch_finish(finished)

    def _watch_finish(self, callback):
        def tick(eventtime):
            # Serialize journal cleanup with selection and cancellation.
            with self.gcode.get_mutex():
                next_time = callback(eventtime)
            if next_time == self.reactor.NEVER:
                self.reactor.unregister_timer(timer)
            return next_time
        timer = self.reactor.register_timer(tick, self.reactor.monotonic() + 0.5)

    def _launch(self, action, guided=None, quiet=False, edit=None):
        if self.work:
            raise ValueError("Another inspection operation is running")
        visual = action not in ("queue", "discover", "preview")
        pose = self._setup_pose() if action == "calibrate" else self._pose() if visual else None
        signature = file_id(self.profiles.stat()) if visual else None
        ref = self.data/("reference-" + self.profile + ".npz")
        ref_signature = file_id(ref.stat()) if ref.exists() else None
        record = self._calibration()
        request = {"release": RELEASE, "action": action, "profiles": str(self.profiles), "profile": self.profile,
                   "capture": record.get("revision"), "data": str(self.data),
                   "socket": os.path.expanduser(self.socket), "origin": self.origin}
        if edit:
            if record.get("revision") != edit["revision"]:
                raise ValueError("Calibration changed. Reload setup")
            request.update(edit)
        stage = tempfile.TemporaryDirectory(prefix="capture-", dir=self.data)
        path = Path(stage.name)
        try:
            if action == "calibrate" and self.setup and (not edit or edit.get("stage")) and self.setup["pose"] != pose:
                raise ValueError("Position changed. Choose the arrangement again")
            if guided:
                request["profiles"] = str(path/"profiles.json")
                atomic_json(request["profiles"], guided)
                plate_config(request["profiles"], self.profile)
            atomic_json(path/"request.json", request)
            env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                       PYTHONDONTWRITEBYTECODE="1")
            proc = subprocess.Popen([os.path.expanduser(self.python), "-m", "lnpb.worker",
                                     str(path/"request.json")], cwd=self.project, env=env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        except BaseException:
            stage.cleanup()
            raise
        work = {"action": action, "process": proc, "stage": stage, "pose": pose,
                "guided": guided, "quiet": quiet, "edit": edit,
                "ticket": self.ticket, "signature": signature, "ref": ref_signature,
                "expires": time.monotonic() + 12}
        self.work = work
        work["timer"] = self.reactor.register_timer(lambda t: self._poll(work, t),
                                                    self.reactor.monotonic() + 0.05)

    def _abort_work(self):
        work, self.work = self.work, None
        if work is None:
            return
        self.reactor.unregister_timer(work["timer"])
        if work["action"] == "settle":
            return
        proc = work["process"]
        if proc.poll() is not None:
            work["stage"].cleanup()
            return
        proc.kill()
        def reap():
            proc.wait()
            work["stage"].cleanup()
        threading.Thread(target=reap, daemon=True).start()

    def _poll(self, work, eventtime):
        if self.work is not work:
            return self.reactor.NEVER
        proc = work["process"]
        if proc.poll() is None and time.monotonic() < work["expires"]:
            return eventtime + 0.05
        with self.gcode.get_mutex():
            if self.work is not work or not self.ready:
                return self.reactor.NEVER
            try:
                if time.monotonic() >= work["expires"]:
                    raise ValueError("Inspection timed out")
                if proc.returncode != 0:
                    raise ValueError("Inspection worker stopped. Check its Python environment")
                stage = Path(work["stage"].name)
                result = read_json(stage/"result.json")
                if result.get("release") != RELEASE:
                    raise ValueError("Worker version mismatch. Restart Klipper while idle")
                if result.get("ok") is not True:
                    if work["action"] == "inspect" and result.get("obstruction"):
                        self._say(result["message"], kind="obstruction")
                        return self.reactor.NEVER
                    raise ValueError(result["message"])
                if work.get("idle_transition") and not work.get("restarted"):
                    if file_id(self.profiles.stat()) != work["signature"]:
                        raise ValueError("Camera configuration changed during inspection")
                    if work["ref"] is not None and file_id(self._reference().stat()) != work["ref"]:
                        raise ValueError("Calibration changed during inspection")
                    self._abort_work()
                    if work["action"] == "inspect":
                        self._check(restarted=True)
                    else:
                        # The reactor can serve a status query while waiting
                        # for settling. Keep the sheet on this capture until
                        # its replacement worker owns the result.
                        self.recapturing = True
                        try:
                            self._launch("calibrate", guided=work["guided"], edit=work["edit"])
                            self.work["restarted"] = True
                        finally:
                            self.recapturing = False
                    return self.reactor.NEVER
                action = work["action"]
                if action == "discover":
                    self._say(result["message"], prompt=False)
                elif action == "preview":
                    os.replace(stage/"preview.jpg", self.profiles.parent/"lnpb-preview.jpg")
                    self._say(result["message"], prompt=False)
                elif action == "queue":
                    self._release(work)
                else:
                    deadline = result["deadline"]
                    if not math.isfinite(deadline) or not 0 <= deadline-time.monotonic() <= 2.2:
                        raise ValueError("Camera decision expired. Recheck")
                    if (self._pose() != work["pose"]
                            or file_id(self.profiles.stat()) != work["signature"]):
                        raise ValueError("Position or camera configuration changed during inspection")
                    profile = self.profile
                    if action == "inspect":
                        ref = self.data/("reference-" + profile + ".npz")
                        if file_id(ref.stat()) != work["ref"]:
                            raise ValueError("Calibration changed during inspection")
                        if result["covered"] and self._automatic() and result["digest"] == self._calibration()["revision"]:
                            self._release(work, deadline)
                        else:
                            self._say("Views match. Observe mode requires a physical check and one-job override",
                                      kind="observe")
                    elif action == "calibrate":
                        if work["edit"] and file_id(self._reference().stat()) != work["ref"]:
                            raise ValueError("Calibration changed during capture")
                        self._save_calibration(work, stage, result)
                        self._say(result["message"])
                    elif action == "completed":
                        os.replace(stage/"completed.jpg", self.data/("completed-" + profile + ".jpg"))
                        if not work["quiet"]:
                            self._say(result["message"])
            except Exception as exc:
                logging.info("LNPB inspection held: %s", display(exc))
                if not work["quiet"]:
                    self._say(exc)
            finally:
                if self.work is work:
                    self._abort_work()
        return self.reactor.NEVER

    def _idle(self):
        if self.work and self.work["action"] == "completed":
            self._abort_work()
        if self.job or self.work or self.sd.current_file or self.sd.is_active():
            raise self.gcode.error("Finish or cancel the current job or inspection first")

    def _matching(self, gcmd, required=False):
        token = gcmd.get("JOB", "" if required else self.ticket)
        if not self.job or not token or token != self.ticket:
            raise gcmd.error("No matching held job. Use LNPB_STATUS")

    def cmd_STATUS(self, gcmd):
        """Show the current profile, held file, job ID and latest result."""
        info = self.get_status(self.reactor.monotonic())
        gcmd.respond_info("LNPB {state} | {profile} | {filename} | {job} | {message}".format(**info))
        if info["capture"] and not self.job:
            gcmd.respond_info("Capture revision " + info["capture"])
        if self.job and self.notice and not self.work:
            self._show_hold()

    def cmd_CAMERAS(self, gcmd):
        """List cameras registered in Moonraker."""
        self._user_launch(gcmd, "discover")

    def cmd_PROFILE(self, gcmd):
        """Select a named plate profile and remember it across restarts."""
        self._idle()
        try:
            name = profile_name(gcmd.get("NAME"))
            plate_config(self.profiles, name)
            self._persist(dict(self.settings, profile=name))
            self.setup = None
        except (ValueError, OSError) as exc:
            raise gcmd.error(display(exc))
        self._say("Selected plate " + name)

    def cmd_SETUP(self, gcmd):
        """Stage the current park for the setup sheet, without changing the active profile."""
        self._idle()
        if gcmd.get("CONFIRM", "") != "PARKED":
            raise gcmd.error("Check the parked position first")
        try:
            pose = self._setup_pose()
            self.setup = {"pose": pose, "park": {"xyz": pose[0], "revision": secrets.token_hex(8)}}
        except ValueError as exc:
            raise gcmd.error(display(exc))

    def _save_calibration(self, work, stage, result):
        # Commit the authority record last. A failed camera attempt never
        # touches active files. Restore both old files on a local write error.
        guided = work["guided"]
        path = stage/"profiles.json" if guided else self.profiles
        specs = plate_config(path, self.profile)
        reference = self._reference()
        layouts = result["arrangements"]
        if not layouts or layouts[0] != specs or len(layouts) != result["positions"]:
            raise ValueError("Calibration layout changed during capture")
        gaps = [blind_cells(layout) for layout in layouts]
        record = {"revision": result["digest"], "approved": None,
                  "config": config_digest(specs, self.origin), "blind": sorted(set().union(*gaps)),
                  "positions": len(layouts), "arrangements": layouts, "gaps": gaps}
        profiles = dict(self.settings.get("calibrations", {}))
        profiles[self.profile] = record
        parks = dict(self.settings["parks"])
        parks[self.profile] = (self.setup["park"] if self.setup and not work.get("edit") else
                               {"xyz": work["pose"][0], "revision": secrets.token_hex(8)})
        if guided:
            previous = read_json(self.profiles)
            atomic_json(self.data/"previous-profiles.json", previous)
        prior = self._calibration()
        def restore_reference(backup):
            os.replace(backup, reference)
            # A failed first replace can leave two names for the same inode.
            backup.unlink(missing_ok=True)
            # Link and rename change ctime. Only refresh that field for the
            # still-identical original inode of an already valid calibration.
            # The worker must still match its exact digest before admission.
            actual = list(file_id(reference.stat()))
            if prior and actual[:-1] == prior["file"][:-1]:
                restored = dict(self.settings["calibrations"])
                restored[self.profile] = dict(prior, file=actual)
                self._persist(dict(self.settings, calibrations=restored))

        with contextlib.ExitStack() as rollback:
            if guided:
                rollback.callback(atomic_json, self.profiles, previous)
                atomic_json(self.profiles, guided)
            if reference.exists():
                os.link(reference, stage/"previous.npz")
                rollback.callback(restore_reference, stage/"previous.npz")
            else:
                rollback.callback(reference.unlink, missing_ok=True)
            os.replace(stage/"reference.npz", reference)
            record["file"] = list(file_id(reference.stat()))
            self._persist(dict(self.settings, parks=parks, calibrations=profiles))
            rollback.pop_all()
        self.setup = None

    def cmd_QUALIFY(self, gcmd):
        """Record the owner's pilot decision for exactly one calibration."""
        self._idle()
        decision = gcmd.get("CONFIRM")
        record = self._calibration()
        if (not record or record["revision"] != gcmd.get("REVISION")
                or decision not in ("PILOT_APPROVED", "OBSERVE")):
            raise gcmd.error("Open setup for the current plate and confirm the pilot decision")
        if decision == "PILOT_APPROVED" and record["blind"]:
            raise gcmd.error("Part of the plate remains unseen. Adjust the views in setup")
        approved = record["revision"] if decision == "PILOT_APPROVED" else None
        profiles = dict(self.settings["calibrations"])
        profiles[self.profile] = dict(record, approved=approved)
        try:
            self._persist(dict(self.settings, calibrations=profiles))
        except OSError as exc:
            raise gcmd.error(display(exc))

    def cmd_SAVE_PARK(self, gcmd):
        """Stage a stationary arrangement for the next reference capture."""
        self.cmd_SETUP(gcmd)
        self._say("Inspection arrangement staged. Calibrate the empty plate")

    def _user_launch(self, gcmd, action):
        try:
            self._launch(action)
        except (ValueError, OSError) as exc:
            raise gcmd.error(display(exc))

    def cmd_CALIBRATE(self, gcmd):
        """Capture all views of a physically verified empty, parked plate."""
        self._idle()
        if gcmd.get("CONFIRM", "") != "EMPTY":
            raise gcmd.error("Physically inspect the entire plate, then use CONFIRM=EMPTY")
        views = gcmd.get("VIEWS", "")
        append = gcmd.get_int("ADD", 0, minval=0, maxval=1)
        position = gcmd.get_int("POSITION", 0, minval=1)
        try:
            layout = validate_views(json.loads(bytes.fromhex(views))) if views else None
            guided = edit = None
            if append or position:
                record = self._calibration()
                if not record or record["revision"] != gcmd.get("REVISION"):
                    raise ValueError("Choose the current calibration before changing a position")
                if (position and append) or position > record["positions"]:
                    raise ValueError("Choose one saved position or add a new one")
                stage = gcmd.get("STAGE", "")
                if layout and (not self.setup or self.setup["park"]["revision"] != stage):
                    raise ValueError("Reopen this position to check the current views")
                edit = {"append": bool(append), "position": position, "revision": record["revision"],
                        "stage": stage,
                        "layout": layout or record["arrangements"][position-1 if position else 0]}
            elif layout and (not self.setup or self.setup["park"]["revision"] != gcmd.get("REVISION")):
                raise ValueError("Choose the park again")
            if layout and (not edit or position == 1):
                guided = read_json(self.profiles)
                guided["profiles"][self.profile]["cameras"] = layout
            self._launch("calibrate", guided=guided, edit=edit)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise gcmd.error(display(exc))

    def cmd_PREVIEW(self, gcmd):
        """Save an annotated camera view in the printer configuration directory."""
        self._idle()
        self._user_launch(gcmd, "preview")

    def cmd_COMPLETED(self, gcmd):
        """Capture a parked finished print without changing its reference."""
        if self.job:
            raise gcmd.error("A new job is held")
        self._user_launch(gcmd, "completed")

    def cmd_RECHECK(self, gcmd):
        """Take fresh images for the held job."""
        self._matching(gcmd)
        self._check()

    def cmd_CANCEL(self, gcmd):
        """Cancel a held request without running the printer's parking macro."""
        self._matching(gcmd)
        self._cancel()

    def cmd_OPTIONS(self, gcmd):
        """Show secondary actions for a held file."""
        self._matching(gcmd, required=True)
        if self.work or self.job["phase"] != "held":
            return
        ticket = " JOB=" + self.ticket
        self._prompt(["begin Held print", "text " + display(self.job["name"]), "text " + self.reason,
                      "button Inspect for one-job override|LNPB_OVERRIDE" + ticket + "|warning",
                      "footer_button Keep held|LNPB_KEEP" + ticket,
                      "footer_button Cancel job|LNPB_CANCEL" + ticket + "|error", "show"])

    def cmd_OVERRIDE(self, gcmd):
        """Open the physical-inspection confirmation for exactly one held job."""
        self._matching(gcmd, required=True)
        if self.job["phase"] != "held":
            raise gcmd.error("Cancel the interrupted start record before resubmitting")
        self._abort_work()
        code = secrets.token_hex(3)
        self.confirmation = (self.ticket, code, time.monotonic() + 30)
        command = "LNPB_CONFIRM JOB=" + self.ticket + " CODE=" + code
        self._say("Physically verify the whole plate is clear. Within 30 seconds use " + command,
                  prompt=False)
        self._prompt(["begin Verify the entire build plate", "text " + display(self.job["name"]),
                      "text Check the actual printer before authorizing this file.",
                      "button I inspected the bed - start this job|" + command + "|warning",
                      "footer_button Keep held|LNPB_KEEP JOB=" + self.ticket + "|primary", "show"])

    def cmd_KEEP(self, gcmd):
        """Withdraw any outstanding confirmation or inspection for this held job."""
        self._matching(gcmd, required=True)
        self.confirmation = None
        self._abort_work()
        if self.notice:
            self._show_hold()
        else:
            self._say("Job remains held")

    def cmd_CONFIRM(self, gcmd):
        """Consume a short-lived, job-specific physical-inspection confirmation."""
        self._matching(gcmd, required=True)
        confirmation, self.confirmation = self.confirmation, None
        if (not confirmation or confirmation[:2] != (self.ticket, gcmd.get("CODE", ""))
                or time.monotonic() > confirmation[2] or self.job["phase"] != "held"):
            raise gcmd.error("Confirmation is invalid or expired. The job is held")
        self._user_launch(gcmd, "queue")

    def get_status(self, eventtime):
        if self.job:
            state = "checking" if self.work else "held"
        elif self.sd.is_active():
            state = "printing"
        elif self.sd.current_file:
            state = self.print_stats.state
        elif self.recapturing:
            state = "calibrate"
        elif self.work:
            state = self.work["action"]
        else:
            state = "idle"
        record = self._calibration()
        # Expose only setup geometry, never arbitrary manual configuration.
        allowed = ("corners", "hidden", "area", "clock", "roi")
        def geometry(layout):
            return {name: {k: view[k] for k in allowed if k in view} for name, view in layout.items()}

        layouts = [geometry(layout) for layout in record.get("arrangements", [])]
        # An old multi-position file cannot confer per-position authority.
        # Its checked profile can still save the operator re-entering corners.
        suggestion = {}
        if not layouts and self.config_key and self.config_key[0] == self.profile:
            suggestion = geometry(self.config_views)
        return {"version": RELEASE, "state": state, "profile": self.profile, "job": self.ticket,
                "filename": self.job["name"] if self.job else "", "message": self.reason,
                "park": self.settings["parks"].get(self.profile),
                "setup": self.setup["park"]["revision"] if self.setup else "",
                "views": layouts[0] if layouts else suggestion, "arrangements": layouts, "gaps": record.get("gaps", []),
                "guided": bool(record), "blind": record.get("blind", []),
                "positions": record.get("positions", 0), "capture": record.get("revision"),
                "automatic": self._automatic()}
