from unittest import TestCase
from unittest.mock import patch
import secrets
from io import BytesIO
from zipfile import ZipFile
import acquisition as aq
import exports
import library
import worker
from catalog import describe
from scrapers import TITLE, fixture, Blocked


class ExportTests(TestCase):
    def setUp(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("network"))
        )
        self.db = library.connect(":memory:")
        self.addCleanup(self.db.dispose)
        with self.db.connect() as c:
            grant = library.rights(c, "fixture")
        self.i = library.save(self.db, describe(grant, fixture(TITLE)))

    def save(self, a, b):
        ver = aq.overview(self.db, self.i)[0].version
        aq.enqueue(self.db, self.i, a, b, ver, secrets.token_hex(16))
        while worker.step(self.db):
            pass

    def test_cumulative(self):
        with self.assertRaises(aq.Invalid):
            exports.publish(self.db, self.i, True)
        self.save("3", "3")
        self.save("1", "1")
        with self.assertRaises(aq.Invalid):
            exports.publish(self.db, self.i, False)
        exports.publish(self.db, self.i, True)
        old = exports.download(self.db, self.i)
        with ZipFile(BytesIO(old)) as z:
            self.assertNotIn("c2.xhtml", z.namelist())
        self.save("1", "3")
        with (
            patch("epub.validate", side_effect=aq.Invalid("failed")),
            self.assertRaises(aq.Invalid),
        ):
            exports.publish(self.db, self.i, False)
        self.assertEqual(exports.download(self.db, self.i), old)
        exports.publish(self.db, self.i, False)
        with ZipFile(BytesIO(exports.download(self.db, self.i))) as z:
            self.assertEqual(
                [n for n in z.namelist() if n.startswith("c")],
                ["c1.xhtml", "c2.xhtml", "c3.xhtml"],
            )
        with self.db.connect() as c:
            self.assertEqual(aq.sql(c, "SELECT count(*) FROM exports").scalar(), 1)
        with self.db.begin() as c:
            aq.sql(c, "UPDATE rights_records SET export_epub=0")
        with self.assertRaises(Blocked):
            exports.download(self.db, self.i)
        with self.assertRaises(Blocked):
            exports.publish(self.db, self.i, False)
        exports.remove(self.db, self.i)
        with self.db.connect() as c:
            for table in (
                "library_items",
                "exports",
                "chapter_content",
                "jobs",
                "acquired",
            ):
                self.assertEqual(aq.sql(c, f"SELECT count(*) FROM {table}").scalar(), 0)

    def test_race_and_corruption(self):
        self.save("1", "1")
        with (
            patch("epub.validate", side_effect=lambda _: self.save("2", "2")),
            self.assertRaises(aq.Invalid),
        ):
            exports.publish(self.db, self.i, True)
        with self.db.begin() as c:
            aq.sql(c, "UPDATE chapter_content SET body='damaged'")
        with self.assertRaises(aq.Invalid):
            exports.publish(self.db, self.i, True)

    def test_removed_links_stay_dead(self):
        self.save("1", "1")
        old = self.i
        exports.remove(self.db, old)
        with self.db.connect() as c:
            grant = library.rights(c, "fixture")
        self.i = library.save(self.db, describe(grant, fixture(TITLE)))
        self.assertNotEqual(old, self.i)
        self.save("1", "1")
        with self.assertRaises(aq.Invalid):
            exports.remove(self.db, old)
        with self.assertRaises(aq.Invalid):
            aq.cancel(self.db, 1)
