from unittest import TestCase
from app import create_app
from catalog import Rights, describe
from scrapers import fixture, TITLE, Blocked, ParseChanged


class CatalogTests(TestCase):
    def test_catalog(self):
        edition = describe(Rights("fixture", True, "original"), fixture(TITLE))
        self.assertEqual(
            edition.chapters,
            (("tide-1", "Low Water"), ("tide-2", "Turning"), ("tide-3", "Home")),
        )
        self.assertFalse(
            describe(Rights("fixture", False, "limited"), fixture(TITLE)).chapters
        )

    def test_metadata_only(self):
        hit = dict(
            url="https://novelphoenix.com/novel/river", title="River", chapter_count=20
        )
        item = describe(Rights("novelphoenix", False, "metadata"), hit)
        self.assertEqual((item.key, item.chapters), ("river", ()))
        with self.assertRaises(Blocked):
            describe(Rights("unknown", False, ""), hit)
        with self.assertRaises(ParseChanged):
            describe(
                Rights("novelphoenix", False, ""), dict(hit, url="https://example.org")
            )

    def test_factory(self):
        app = create_app({"SOURCE": "fixture", "DATABASE": ":memory:"})
        self.addCleanup(app.extensions["library"].dispose)
        self.assertIn(TITLE, app.test_client().get("/").text)
