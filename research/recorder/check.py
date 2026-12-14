"""Disposable local tests. Never access a printer."""

import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

import recorder as r


class Safety(unittest.TestCase):
    def setUp(self):
        self.start = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        r.ROOT = Path(self.tmp.name).resolve() / "lab"
        r.ROOT.mkdir()
        os.chdir(r.ROOT)
        for name in ["images", "codes", "reports"]:
            Path(name).mkdir()
        self.c = r.db()
        r.init(self.c)
        r.cfg = {"printers": {"p": {"A": "camera"}}, "budgetGB": 100, "reserveGB": 0}
        r.began = 10
        r.size[0] = 0

    def tearDown(self):
        self.c.close()
        os.chdir(self.start)
        self.tmp.cleanup()

    def add(
        self, t, value=120, reason="", pose="a", p="p", state="complete", job="J", lag=1
    ):
        b = io.BytesIO()
        Image.new("RGB", (320, 180), (value, 100, 100)).save(b, "JPEG")
        b = b.getvalue()
        i = r.uuid.uuid4().hex
        f = r.framepath(i)
        f.write_bytes(b)
        self.c.execute("insert into owned values(?,?)", (i, str(f.stat().st_ino)))
        self.c.execute(
            "insert into frames values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,null)",
            (
                i,
                t,
                t + lag,
                p,
                "A",
                job,
                state,
                pose,
                320,
                180,
                len(b),
                r.digest(b),
                reason,
                r.signature(b)[2],
            ),
        )
        return f

    def prune(self, enable=True):
        return r.prune(self.c, "p", "A", 9999, enable)[0]

    def test_idle(self):
        photos = [self.add(i * 10) for i in range(65)]
        self.assertEqual(self.prune(False), 0)
        self.assertEqual(self.prune(), 61)
        self.assertEqual(
            [i for i, p in enumerate(photos) if p.exists()], [0, 30, 60, 64]
        )
        self.assertEqual(len(Path("deletions.jsonl").read_text().splitlines()), 122)
        self.assertEqual(self.prune(), 0)

    def test_protected(self):
        photos = [self.add(i * 10, reason="active") for i in range(6)]
        photos[2].write_bytes(b"corrupt")
        self.assertEqual(self.prune(), 0)
        self.assertTrue(all(f.exists() for f in photos))

    def test_scope(self):
        sentinel = Path("images/original.jpg")
        sentinel.write_bytes(b"private")
        for i in range(5):
            self.add(i * 10, p="other")
        self.add(0)
        x = self.add(10)
        self.add(20)
        self.c.execute("delete from owned")
        self.assertEqual(self.prune(), 0)
        self.assertTrue(x.exists())
        self.assertTrue(sentinel.exists())

    def test_changes(self):
        for i, v in enumerate([120, 120, 170, 120, 120]):
            self.add(i * 10, value=v)
        self.add(50, pose="b")
        self.add(60, state="unknown")
        self.add(70, state="printing")
        self.assertEqual(self.prune(), 0)

    def test_corrupt(self):
        self.add(0)
        f = self.add(10)
        self.add(20)
        f.write_bytes(b"bad")
        self.assertEqual(self.prune(), 1)
        self.assertFalse(f.exists())

    def test_anchor(self):
        self.add(0).write_bytes(b"bad")
        self.add(10)
        self.add(20)
        self.assertEqual(self.prune(), 0)

    def test_export(self):
        self.add(12)
        path = Path(self.tmp.name) / "test.zip"
        r.export(self.c, path)
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())

    def test_transition(self):
        self.c.execute(
            "insert into jobs values('p','J',100,140,'completed','a','','abc')"
        )
        self.c.execute(
            "insert into jobs values('p','K',180,null,'in_progress','a','','abc')"
        )
        self.add(95, lag=10)
        for t in [105, 115, 125, 135]:
            self.add(t, state="printing")
        self.add(145)
        self.add(175, lag=10)
        self.c.execute("insert into events values(155,'p','scene_change','[]')")
        self.assertTrue(r.sequences(self.c)[0]["missing"])
        self.add(88)
        self.add(172)
        self.assertFalse(r.sequences(self.c)[0]["missing"])
        self.assertEqual(r.sequences(self.c)[0]["removal"], "unverified")

    def test_concurrent_capture(self):
        for k in range(100):
            self.add(10 * k)
        writer = r.db()
        try:
            for row, anchor, after in r.candidates(self.c, "p", "A", 990):
                r.event(writer, "p", "status", {})
                self.c.execute(
                    "update frames set removed='simulated' where id=?", (row["id"],)
                )
        finally:
            writer.close()
        self.assertGreater(
            self.c.execute(
                "select count(*) from frames where removed is not null"
            ).fetchone()[0],
            80,
        )

    def test_external_volume(self):
        self.addCleanup(setattr, r, "UNIT", r.UNIT)
        self.addCleanup(setattr, r, "ARCHIVE_ID", r.ARCHIVE_ID)
        settings = dict(
            archive=str(r.ROOT), archive_id="expected", allocation_unit=131072
        )
        with self.assertRaises(OSError):
            r.select_storage(settings)
        marker = r.ROOT / ".archive-id"
        marker.write_text("different")
        with self.assertRaises(RuntimeError):
            r.select_storage(settings)
        marker.write_text("expected")
        r.select_storage(settings)
        self.assertEqual(r.allocated(131072), 131072)
        self.assertEqual(r.allocated(131073), 262144)
        marker.write_text("replacement")
        with self.assertRaises(RuntimeError):
            r.room(1)

    def test_capacity(self):
        r.size[0] = 100_000_000_000
        self.assertFalse(r.room(1))


if __name__ == "__main__":
    unittest.main()
