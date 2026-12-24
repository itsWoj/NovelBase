import worker
import hashlib
from unittest import TestCase
from unittest.mock import patch
import secrets
from catalog import describe
from scrapers import TITLE, fixture, Blocked
import library
import acquisition as aq


class AcquisitionTests(TestCase):
    def setUp(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("network"))
        )
        self.db = library.connect(":memory:")
        self.addCleanup(self.db.dispose)
        with self.db.connect() as c:
            grant = library.rights(c, "fixture")
        self.item = library.save(self.db, describe(grant, fixture(TITLE)))
        with self.db.connect() as c:
            self.version = aq.catalog(c, self.item).version

    def queue(self, a="1", b="2", key=None):
        return aq.enqueue(
            self.db, self.item, a, b, self.version, key or secrets.token_hex(16)
        )

    def test_bounds(self):
        for a, b in [
            ("0", "2"),
            ("3", "2"),
            ("1", "4"),
            ("1.5", "2"),
            ("1", ""),
            ("-1", "2"),
        ]:
            with self.assertRaises(aq.Invalid):
                self.queue(a, b)
        with patch("acquisition.MAX_RANGE", 1), self.assertRaises(aq.Invalid) as error:
            self.queue()
        self.assertEqual(error.exception.status, 429)
        with patch("acquisition.MAX_TOTAL", 1), self.assertRaises(aq.Invalid):
            self.queue()
        self.version = "stale"
        with self.assertRaises(aq.Invalid):
            self.queue()

    def test_replay(self):
        k = secrets.token_hex(16)
        self.assertEqual(self.queue(key=k), self.queue(key=k))
        with self.assertRaises(aq.Invalid):
            self.queue("1", "3", k)
        with self.assertRaises(aq.Invalid):
            self.queue()
        with self.db.connect() as c:
            self.assertEqual(
                list(
                    aq.sql(
                        c, "SELECT chapter FROM job_items ORDER BY position"
                    ).scalars()
                ),
                ["tide-1", "tide-2"],
            )

    def test_denied(self):
        with self.db.begin() as c:
            aq.sql(c, "UPDATE rights_records SET store_text=0")
        with self.assertRaises(Blocked):
            self.queue()

    def status(self, job):
        with self.db.connect() as c:
            return aq.lookup(c, job).state

    def test_overlap(self):
        with patch("worker.fetch", wraps=worker.fetch) as get:
            for a, b in [("1", "2"), ("2", "3"), ("1", "3")]:
                job = self.queue(a, b)
                for _ in range(int(b) - int(a) + 1):
                    self.assertTrue(worker.step(self.db))
                self.assertEqual(self.status(job), "completed")
            self.assertEqual(get.call_count, 3)
        with self.db.connect() as c:
            self.assertEqual(
                aq.sql(c, "SELECT manifest_version FROM library_items").scalar(), 3
            )
            rows = aq.sql(c, "SELECT * FROM chapter_content").all()
            self.assertEqual(len(rows), 3)
            for row in rows:
                self.assertEqual(
                    row.digest, hashlib.sha256(row.body.encode()).hexdigest()
                )
                self.assertTrue(row.evidence and row.attribution)

    def test_expiry(self):
        job = self.queue()
        stale = worker.claim(self.db, 1)
        self.assertIsNone(worker.claim(self.db, 2))
        fresh = worker.claim(self.db, 32)
        worker.finish(self.db, stale, 33, body="stale")
        worker.finish(self.db, fresh, 34, body="good")
        worker.step(self.db, lambda: 40)
        self.assertEqual(self.status(job), "completed")
        with self.db.connect() as c:
            self.assertEqual(
                aq.sql(
                    c, "SELECT body FROM chapter_content WHERE chapter='tide-1'"
                ).scalar(),
                "good",
            )

    def test_cancel(self):
        job = self.queue()
        worker.step(self.db)
        task = worker.claim(self.db, 9999999999)
        aq.cancel(self.db, job)
        worker.finish(self.db, task, 9999999999, body="late")
        self.assertEqual(self.status(job), "cancelled")
        self.assertEqual(aq.overview(self.db, self.item)[1], {"tide-1"})

    def test_revocation(self):
        job = self.queue()
        task = worker.claim(self.db, 0)
        with self.db.begin() as c:
            aq.sql(c, "UPDATE sources SET enabled=0")
        worker.finish(self.db, task, 1, body="late")
        self.assertEqual(self.status(job), "blocked")
        with self.db.connect() as c:
            self.assertFalse(aq.sql(c, "SELECT * FROM acquired").all())

    def test_retry(self):
        job = self.queue()
        with patch("worker.fetch", side_effect=TimeoutError) as get:
            for t in (0, 1, 2, 3, 6):
                worker.step(self.db, lambda: t)
            self.assertEqual(get.call_count, 3)
        worker.step(self.db, lambda: 8)
        self.assertEqual(self.status(job), "partial")

    def test_sanitize(self):
        self.assertEqual(worker.clean("<script>x</script><p onclick='x'>ok</p>"), "ok")
        for raw in ("", "<script>x</script>", "x" * (worker.MAX_BYTES + 1)):
            with self.assertRaises(ValueError):
                worker.clean(raw)

    def test_reopen_after_interruption(self):
        import tempfile
        from pathlib import Path

        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "restart.sqlite"
        self.db = library.connect(path)
        with self.db.connect() as c:
            grant = library.rights(c, "fixture")
        self.item = library.save(self.db, describe(grant, fixture(TITLE)))
        job = self.queue()
        worker.step(self.db, lambda: 0)
        worker.claim(self.db, 1)
        self.db.dispose()
        self.db = library.connect(path)
        self.addCleanup(self.db.dispose)
        with patch("worker.fetch", wraps=worker.fetch) as get:
            worker.step(self.db, lambda: 32)
            get.assert_called_once_with("tide-2")
        self.assertEqual(self.status(job), "completed")
        self.assertEqual(len(aq.overview(self.db, self.item)[1]), 2)
