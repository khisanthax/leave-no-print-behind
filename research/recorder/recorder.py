"""Temporary, workstation-only evidence collection. All times are Unix UTC."""

import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import numpy as np
from PIL import Image

from bridge import Fleet

APP = ROOT = Path(__file__).resolve().parent
UNIT = 1
ARCHIVE_ID = None
os.chdir(ROOT)
lock = threading.RLock()
stop = threading.Event()


def now():
    return time.time()


def stamp(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def config():
    return json.loads((APP / "settings.json").read_text())


def atomic(p, b):
    p = APP / p if p == "status.json" else Path(p)
    tmp = p.with_name(uuid.uuid4().hex + ".tmp")
    with tmp.open("xb") as f:
        f.write(b)
    tmp.replace(p)


def save(p, o):
    atomic(p, json.dumps(o, indent=1).encode())


def db():
    c = sqlite3.connect("ledger.sqlite", timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def init(c):
    c.executescript("""
 pragma journal_mode=WAL;
 create table if not exists events(t real,p text,kind text,data text);
 create index if not exists et on events(p,t);
 create table if not exists frames(id text primary key,t real,received real,p text,cam text,job text,state text,pose text,w int,h int,n int,sha text,keep text,sig blob,removed text);
 create index if not exists time_idx on frames(t);
 create index if not exists cam_idx on frames(cam,t);
 create table if not exists owned(id text primary key,inode text);
 create index if not exists ft on frames(p,t);
 create table if not exists jobs(p text,j text,start real,end real,state text,filename text,detail text,code text,primary key(p,j));
 """)


def event(c, p, k, data):
    c.execute("insert into events values(?,?,?,?)", (now(), p, k, json.dumps(data)))


def check_storage():
    if ARCHIVE_ID is not None and (ROOT / ".archive-id").read_text() != ARCHIVE_ID:
        raise RuntimeError("Unexpected recorder volume")


def select_storage(settings):
    global ROOT, UNIT, ARCHIVE_ID
    if "archive" not in settings:
        return
    target = Path(settings["archive"])
    if (
        not target.is_absolute()
        or target.resolve() != target
        or not settings.get("archive_id")
    ):
        raise ValueError(
            "Use an absolute, dedicated archive directory with an identity marker"
        )
    if any((x / ".git").exists() for x in [target, *target.parents]):
        raise ValueError("Archive must stay outside Git")
    if not (target / "ledger.sqlite").is_file():
        raise RuntimeError("Missing archive ledger")
    ROOT = target
    ARCHIVE_ID = settings["archive_id"]
    UNIT = int(settings["allocation_unit"])
    if UNIT < 1:
        raise ValueError("Invalid allocation unit")
    check_storage()
    os.chdir(ROOT)


def allocated(n):
    return ((n + UNIT - 1) // UNIT) * UNIT


def usage():
    check_storage()
    return sum(
        allocated(x.stat().st_size) for x in ROOT.iterdir() if x.is_file()
    ) + sum(
        allocated(x.stat().st_size)
        for folder in ["images", "codes", "reports"]
        for x in Path(folder).glob("*")
        if x.is_file()
    )


def room(n):
    check_storage()
    n = allocated(n)
    return (
        size[0] + n + 1_700_000_000 < cfg["budgetGB"] * 1e9
        and shutil.disk_usage(ROOT).free > cfg["reserveGB"] * 1e9 + n
    )


def framepath(i):
    if not re.fullmatch("[0-9a-f]{32}", i):
        raise ValueError()
    return Path("images", i + ".jpg")


def signature(b):
    with Image.open(io.BytesIO(b)) as im:
        if im.format != "JPEG" or b"\xff\xd9" not in b[-64:]:
            raise ValueError()
        im.load()
        return (
            im.width,
            im.height,
            im.convert("RGB").resize((160, 90), Image.Resampling.BOX).tobytes(),
        )


def similar(a, b):
    d = np.abs(
        np.frombuffer(a, np.uint8).astype("i2") - np.frombuffer(b, np.uint8)
    ).reshape(90, 160, 3)
    return (
        d.mean() < 2.5
        and d.max() < 24
        and d.reshape(18, 5, 32, 5, 3).mean((1, 3)).max() < 7
    )


def capture(p, cam, name, job, state, pose, reason):
    t = now()
    c = db()
    try:
        b = fleet.call("snapshot", printer=p, camera=name)
        end = now()
        try:
            w, h, s = signature(b)
        except (OSError, ValueError):
            event(c, p, "corrupt_rejected", [cam, len(b), digest(b)])
            return
        i = uuid.uuid4().hex
        with lock:
            if not room(len(b)):
                event(c, p, "capacity", cam)
                return
            prev = recent.get(cam)
            if (
                prev
                and state in ("complete", "cancelled", "standby")
                and (not similar(s, prev[0]) or pose != prev[1])
            ):
                event(c, p, "scene_change", [cam, prev[2], i, job])
                c.execute(
                    "update frames set keep='before_change',sig=null where id=? and keep=''",
                    (prev[2],),
                )
                reason = reason or "changed_or_uncertain"
            recent[cam] = (s, pose, i)
            atomic(framepath(i), b)
            size[0] += allocated(len(b))
            c.execute(
                "insert into owned values(?,?)", (i, str(framepath(i).stat().st_ino))
            )
            c.execute(
                "insert into frames values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,null)",
                (
                    i,
                    t,
                    end,
                    p,
                    cam,
                    job,
                    state,
                    pose,
                    w,
                    h,
                    len(b),
                    digest(b),
                    reason,
                    s if not reason else None,
                ),
            )
    except Exception as e:
        event(c, p, "image_error", [cam, type(e).__name__])
    finally:
        c.close()


def code(p, j, f, start):
    c = db()
    tmp = ROOT / "codes" / (uuid.uuid4().hex + ".part")
    try:
        if not f or any(x in ("", ".", "..") for x in f.split("/")) or "\\" in f:
            return

        def meta():
            r = fleet.get(p, "/server/files/metadata?filename=" + quote(f, safe=""))
            return [r["modified"], r["size"]]

        m = meta()
        if m[0] > start or m[1] > 500_000_000 or not room(m[1]):
            event(c, p, "code_unavailable", j)
            return
        r = fleet.call(
            "file_manager",
            printer=p,
            action="download",
            path="gcodes/" + f,
            local_path=str(tmp),
        )
        with tmp.open("rb") as stream:
            h = hashlib.file_digest(stream, "sha256").hexdigest()
        if h != r["sha256"] or tmp.stat().st_size != m[1] or m != meta():
            raise ValueError()
        with lock:
            dest = Path("codes", h + ".gcode")
            if not dest.exists():
                tmp.replace(dest)
                size[0] += allocated(m[1])
            c.execute("update jobs set code=? where p=? and j=?", (h, p, j))
            event(c, p, "source", [j, m, h])
    except Exception as e:
        event(c, p, "code_error", [j, type(e).__name__])
    finally:
        tmp.unlink(missing_ok=True)
        c.close()


def monitor(p, cams):
    c = db()
    prev = None
    pending = {}
    nextshot = history = burst = post = 0
    last = 0
    job = None
    attempt = {}
    while not stop.is_set():
        t = now()
        reason = ""
        state = "unknown"
        pose = ""
        try:
            q = fleet.get(
                p,
                "/printer/objects/query?print_stats&toolhead=position,homed_axes&gcode_move=gcode_position&virtual_sdcard=progress,file_position",
            )
            obj = q["status"]
            s = obj["print_stats"]
            state = s["state"]
            fn = s.get("filename")
            pose = json.dumps(
                [
                    obj.get("toolhead", {}).get("homed_axes"),
                    [round(x, 1) for x in obj["toolhead"]["position"][:3]],
                ]
            )
            event(c, p, "status", q)
            transition = prev != (state, fn) or t - last > 8
            if transition:
                event(c, p, "transition", [prev, state, fn])
                burst = t + 60
                post = t + 600
                with lock:
                    c.execute(
                        "update frames set keep='transition',sig=null where p=? and t>=? and keep='' and removed is null",
                        (p, t - 600),
                    )
                nextshot = 0
            if transition or t >= history:
                jobs = fleet.get(p, "/server/history/list?limit=10&order=desc")["jobs"]
                job = None
                for rank, r in enumerate(jobs):
                    j = r["job_id"]
                    start = r["start_time"]
                    end = r.get("end_time")
                    if (
                        not rank
                        and r["filename"] == fn
                        and (
                            (
                                state in ("paused", "printing")
                                and not end
                                and r["status"] in ("in_progress", "paused")
                            )
                            or (
                                state == "complete"
                                and end
                                and r["status"] == "completed"
                            )
                            or (
                                state == "cancelled"
                                and end
                                and r["status"] == "cancelled"
                            )
                        )
                    ):
                        job = j
                    detail = json.dumps(
                        {
                            k: v
                            for k, v in r.items()
                            if k not in ("user", "metadata", "auxiliary_data")
                        }
                    )
                    c.execute(
                        "insert into jobs values(?,?,?,?,?,?,?,null) on conflict(p,j) do update set end=excluded.end,state=excluded.state,detail=excluded.detail",
                        (p, j, start, end, r["status"], r["filename"], detail),
                    )
                    if end and end >= began - 600:
                        with lock:
                            c.execute(
                                "update frames set keep='history',sig=null where p=? and t between ? and ? and keep='' and removed is null",
                                (p, start - 600, end + 600),
                            )
                    if (
                        (j == job or (end and end >= began))
                        and t > attempt.get(j, 0)
                        and not c.execute(
                            "select code from jobs where p=? and j=?", (p, j)
                        ).fetchone()[0]
                    ):
                        attempt[j] = t + 1800
                        pool.submit(code, p, j, r["filename"], start)
                history = t + (5 if fn and job is None else 60)
            prev = (state, fn)
            last = t
            if state not in ("complete", "cancelled", "standby"):
                reason = "active_or_uncertain"
            elif t < post:
                reason = "transition"
        except Exception as e:
            reason = "uncertain"
            job = None
            prev = None
            event(c, p, "status_error", type(e).__name__)
        if t >= nextshot:
            for cam, name in cams.items():
                if cam not in pending or pending[cam].done():
                    pending[cam] = pool.submit(
                        capture, p, cam, name, job, state, pose, reason
                    )
                else:
                    event(c, p, "busy", cam)
            nextshot = t + (cfg["burst"] if t < burst else 10)
        stop.wait(max(0.05, min(t + 2, nextshot) - now()))
    c.close()


def candidates(c, p, cam, until):
    anchor = None
    last = None
    pending = None

    def batches():
        # Release the read snapshot before writing. Status and capture writers
        # continue to append while the nightly pass works on earlier rows.
        previous = -1
        while True:
            batch = c.execute(
                "select rowid as idx,* from frames where p=? and cam=? and t<? and rowid>? and removed is null order by rowid limit 64",
                (p, cam, until, previous),
            ).fetchall()
            if not batch:
                return
            previous = batch[-1]["idx"]
            yield from batch

    for r in batches():
        if (
            r["keep"]
            or not r["sig"]
            or not r["pose"]
            or r["state"] not in ("complete", "standby", "cancelled")
        ):
            anchor = last = pending = None
            continue
        if (
            anchor is None
            or not 0 < r["t"] - last["t"] <= 16
            or any(r[k] != last[k] for k in ("state", "job", "pose", "w", "h"))
            or not similar(r["sig"], anchor["sig"])
            or not similar(r["sig"], last["sig"])
        ):
            anchor = last = r
            pending = None
            continue
        if pending:
            yield pending, anchor, r
        pending = None
        if r["t"] - anchor["t"] >= 300:
            anchor = r
        else:
            pending = r
        last = r


def intact(r):
    f = framepath(r["id"])
    return f.is_file() and not f.is_symlink() and digest(f.read_bytes()) == r["sha"]


def prune(c, p, cam, until, enabled):
    count = total = 0
    for r, a, before in candidates(c, p, cam, until):
        i = r["id"]
        f = framepath(i)
        with lock:
            if (
                Path("export.lock").exists()
                or not enabled
                or f.is_symlink()
                or f.resolve().parent != ROOT / "images"
                or not f.is_file()
            ):
                continue
            if not intact(a) or not intact(before):
                continue
            row = c.execute(
                "select keep,removed from frames where id=?", (i,)
            ).fetchone()
            if not row or row[0] or row[1]:
                continue
            b = f.read_bytes()
            own = c.execute("select inode from owned where id=?", (i,)).fetchone()
            if not own or own[0] != str(f.stat().st_ino) or f.stat().st_nlink != 1:
                continue
            why = "idle near duplicate"
            try:
                signature(b)
            except (OSError, ValueError):
                why = "invalid idle image"
            else:
                if digest(b) != r["sha"]:
                    continue
            item = dict(
                action="intent",
                id=i,
                sha=r["sha"],
                camera=cam,
                received=r["received"],
                bytes=len(b),
                reason=why,
                utc=stamp(now()),
            )
            with open("deletions.jsonl", "a", encoding="utf8") as m:
                m.write(json.dumps(item) + "\n")
                m.flush()
                os.fsync(m.fileno())
            check_storage()
            f.unlink()
            c.execute(
                "update frames set removed=?,sig=null where id=?", (item["utc"], i)
            )
            item["action"] = "deleted"
            with open("deletions.jsonl", "a", encoding="utf8") as m:
                m.write(json.dumps(item) + "\n")
            count += 1
            total += len(b)
            size[0] -= allocated(len(b))
    return count, total


def sequences(c):
    rows = []
    for j in c.execute(
        "select * from jobs where start>=? or end>=? or end is null order by start",
        (began - 600, began - 600),
    ):
        p = j["p"]
        a = j["start"]
        b = j["end"]
        n = c.execute(
            "select min(start) from jobs where p=? and start>?", (p, a)
        ).fetchone()[0]
        left = a - 600
        right = min(n + 60 if n else now(), now())
        cams = {}
        missing = []
        if not j["code"]:
            missing.append("source G-code")
        if j["state"] != "completed" or not b:
            missing.append("completed history")
        if not n:
            missing.append("following start")
        for cam in cfg["printers"][p]:
            records = list(
                c.execute(
                    "select t,received,job,state from frames where p=? and cam=? and t between ? and ? and removed is null order by t",
                    (p, cam, left, right),
                )
            )
            ts = [
                r[0]
                for r in records
                if r["state"] != "unknown" and r["received"] >= r["t"]
            ]
            coverage = dict(
                count=len(ts),
                pre=any(
                    a - 30 <= x <= y < a and state != "unknown"
                    for x, y, job, state in records
                ),
                completion=bool(
                    b
                    and any(
                        b <= x <= y < min(b + 30, n or right)
                        and job == j["j"]
                        and state == "complete"
                        for x, y, job, state in records
                    )
                ),
                next_pre=bool(
                    n
                    and b
                    and any(
                        max(b, n - 30) <= x <= y < n and state != "unknown"
                        for x, y, job, state in records
                    )
                ),
                max_print_gap=None,
            )
            if b and b > a:
                during = (
                    [a]
                    + [
                        x
                        for x, y, job, state in records
                        if a < x <= y < b
                        and job == j["j"]
                        and state in ("printing", "paused")
                    ]
                    + [b]
                )
                coverage["max_print_gap"] = round(max(np.diff(during)), 2)
            if not all(
                [
                    coverage["pre"],
                    coverage["completion"],
                    coverage["next_pre"],
                    coverage["max_print_gap"] is not None
                    and coverage["max_print_gap"] <= 16,
                ]
            ):
                missing.append(cam + " incomplete window")
            cams[cam] = coverage
        if c.execute(
            "select 1 from events where (p=? and kind='status_error' or kind='start') and t between ? and ? limit 1",
            (p, left, right),
        ).fetchone():
            missing.append("status gap or restart")
        changes = [
            dict(time=x["t"], frames=json.loads(x["data"])[:3])
            for x in c.execute(
                "select t,data from events where p=? and kind='scene_change' and t between ? and ? order by t",
                (p, b or right, n or right),
            )
        ]
        if not changes:
            missing.append("no post-job change observed")
        if b and n:
            gaps = c.execute(
                "select max(t-prev) from (select t,lag(t) over(order by t) prev from events where p=? and kind='status' and t between ? and ?)",
                (p, a - 30, n + 30),
            ).fetchone()[0]
            if gaps and gaps > 15:
                missing.append("sampling gap")
        rows.append(
            dict(
                possible_removal_or_lighting=changes,
                printer=p,
                job=j["j"],
                start=a,
                end=b,
                next_start=n,
                left=left,
                right=right,
                coverage=cams,
                missing=missing,
                removal="unverified",
                code=j["code"],
            )
        )
    return rows


def report(c, run):
    before = usage()
    total = count = 0
    for p, cams in cfg["printers"].items():
        for cam in cams:
            k, n = prune(c, p, cam, now() - 1200, run)
            count += k
            total += n
    rows = sequences(c)
    return dict(
        utc=stamp(now()),
        cleanup_enabled=run,
        budget=cfg["budgetGB"] * 1e9,
        free=shutil.disk_usage(ROOT).free,
        before=before,
        used=usage(),
        deleted=count,
        bytes_recovered=total,
        complete_windows=sum(not r["missing"] for r in rows),
        verified_removals=0,
        sequences=rows,
        events=[
            dict(r)
            for r in c.execute(
                "select p,kind,count(*) as n from events where t>? group by p,kind",
                (now() - 86400,),
            )
        ],
    )


def export(c, dest):
    if Path(dest).resolve().is_relative_to(ROOT):
        raise ValueError("export outside recorder")
    c.execute("begin")
    with lock, zipfile.ZipFile(dest, "x", allowZip64=True) as z:
        rows = sequences(c)
        z.writestr("sequences.json", json.dumps(rows, indent=1))
        for table in ["jobs", "events", "frames"]:
            with z.open(table + ".jsonl", "w", force_zip64=True) as out:
                for r in c.execute("select * from " + table):
                    item = dict(r)
                    item.pop("sig", None)
                    out.write((json.dumps(item) + "\n").encode())
        for r in c.execute("select * from frames where removed is null"):
            f = framepath(r["id"])
            if f.is_symlink() or f.resolve().parent != ROOT / "images":
                raise ValueError()
            b = f.read_bytes()
            if digest(b) != r["sha"]:
                raise ValueError("changed image")
            z.writestr(str(f).replace(os.sep, "/"), b)
        for r in c.execute("select distinct code from jobs where code is not null"):
            h = r[0]
            assert re.fullmatch("[0-9a-f]{64}", h)
            b = Path("codes", h + ".gcode").read_bytes()
            if digest(b) != h:
                raise ValueError()
            z.writestr("codes/" + h + ".gcode", b)
        for f in Path("reports").glob("????-??-??.json"):
            if not f.is_symlink():
                z.write(f)
        if Path("deletions.jsonl").exists():
            z.write("deletions.jsonl")
        z.writestr("cameras.json", json.dumps(cfg["printers"]))


def run():
    global fleet, pool, began
    import msvcrt

    handle = open(APP / "instance.lock", "a+b")
    handle.seek(0)
    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    for folder in ("images", "codes", "reports"):
        Path(folder).mkdir(exist_ok=True)
        if Path(folder).resolve() != ROOT / folder:
            raise RuntimeError("redirected archive")
    (APP / "stop.flag").unlink(missing_ok=True)
    c = db()
    init(c)
    began = c.execute("select min(t) from events").fetchone()[0] or now()
    event(c, "", "start", os.getpid())
    size[0] = usage()
    fleet = Fleet()
    pool = ThreadPoolExecutor(12)
    tasks = [pool.submit(monitor, p, cams) for p, cams in cfg["printers"].items()]
    nextmeasure = retry = 0
    maintenance = None

    def nightly(day):
        con = db()
        try:
            save("reports/" + day + ".json", report(con, config()["cleanup"] is True))
        finally:
            con.close()

    try:
        while not (APP / "stop.flag").exists() and now() < cfg["until"]:
            if (
                shutil.disk_usage(ROOT).free < 1_000_000_000
                or size[0] >= cfg["budgetGB"] * 1e9 - 50_000_000
            ):
                event(c, "", "hard_limit", None)
                break
            if getattr(fleet, "dead", False):
                event(c, "", "bridge_exit", None)
                try:
                    old = fleet
                    fleet = Fleet()
                    old.close()
                except Exception:
                    time.sleep(10)
                    continue
            for task in tasks:
                if task.done():
                    task.result()
                    raise RuntimeError("monitor stopped")
            if maintenance and maintenance.done():
                if maintenance.exception():
                    event(c, "", "report_error", type(maintenance.exception()).__name__)
                    retry = now() + 600
                maintenance = None
            if now() >= nextmeasure:
                size[0] = usage()
                nextmeasure = now() + 60
            day = dt.date.today().isoformat()
            if (
                not maintenance
                and now() > retry
                and not Path("reports/" + day + ".json").exists()
            ):
                maintenance = pool.submit(nightly, day)
            save(
                "status.json",
                dict(
                    pid=os.getpid(),
                    archive=str(ROOT),
                    utc=stamp(now()),
                    until=stamp(cfg["until"]),
                    used=size[0],
                    capacity=room(0),
                    cameras=[
                        dict(r)
                        for r in c.execute(
                            "select cam,w,h,max(received) as latest,count(*) as samples,round(avg(n)) as bytes from frames where t>? group by cam",
                            (now() - 300,),
                        )
                    ],
                ),
            )
            time.sleep(3)
    finally:
        stop.set()
        pool.shutdown()
        fleet.close()
        event(c, "", "stop", os.getpid())
        save("status.json", dict(stopped=stamp(now()), used=usage()))
        c.close()


size = [0]
recent = {}
if __name__ == "__main__":
    if any((x / ".git").exists() for x in [ROOT, *ROOT.parents]):
        raise RuntimeError("copy outside Git first")
    cfg = config()
    import sys

    cmd = sys.argv[1]
    if cmd in ("run", "report", "export"):
        select_storage(cfg)
    if cmd == "run":
        run()
    elif cmd == "report":
        c = db()
        began = c.execute("select min(t) from events").fetchone()[0]
        save("preview.json", report(c, False))
    elif cmd == "stop":
        (APP / "stop.flag").touch()
    elif cmd == "status":
        print((APP / "status.json").read_text())
    elif cmd == "export":
        c = db()
        began = c.execute("select min(t) from events").fetchone()[0]
        Path("export.lock").touch(exist_ok=False)
        try:
            export(c, sys.argv[2])
        finally:
            Path("export.lock").unlink()
