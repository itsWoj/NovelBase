import tempfile
from pathlib import Path
from unittest import TestCase
from sqlalchemy.exc import IntegrityError
from dataclasses import replace
from catalog import describe
from scrapers import Blocked, fixture, TITLE
from library import connect, rights, save, items


class StorageTests(TestCase):
    def setUp(self):
        self.path = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.sqlite"
        )
        self.db = connect(self.path)
        self.addCleanup(self.db.dispose)
        with self.db.connect() as conn:
            self.item = describe(rights(conn, "fixture"), fixture(TITLE))

    def test_duplicate_restart(self):
        key = save(self.db, self.item)
        self.assertEqual(key, save(self.db, self.item))
        self.db.dispose()
        reopened = connect(self.path)
        self.addCleanup(reopened.dispose)
        self.assertEqual(list(items(reopened, key)), [(key, self.item)])
        self.assertEqual(len(list(items(reopened))), 1)
        self.assertFalse(list(items(reopened, 999)))

    def test_rollback(self):
        with self.assertRaises(IntegrityError):
            save(self.db, replace(self.item, chapters=(("a", None),)))
        self.assertFalse(list(items(self.db)))

    def test_revoke(self):
        key = save(self.db, self.item)
        with self.db.begin() as conn:
            conn.exec_driver_sql("UPDATE sources SET enabled=0")
        with self.assertRaises(Blocked):
            save(self.db, self.item)
        with self.assertRaises(Blocked):
            list(items(self.db, key))
        self.assertEqual(list(items(self.db)), [(key, None)])

    def test_simultaneous(self):
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(2) as pool:
            ids = list(pool.map(lambda _: save(self.db, self.item), range(4)))
        self.assertEqual(len(set(ids)), 1)
