from unittest import TestCase
from unittest.mock import patch

from requests import Timeout

from app import create_app
import requests
from scrapers import SOURCES, Source
from scrapers.novelphoenix import novel_search


app = create_app({"DATABASE": ":memory:"})


@patch("requests.get")
class SearchTests(TestCase):
    def search(self, title):
        adapter = Source(
            lambda q: novel_search(q, transport=requests.get),
            frozenset({"search", "metadata"}),
            True,
        )
        with (
            patch.dict(app.config, SOURCE="fixture"),
            patch.dict(SOURCES, fixture=adapter),
        ):
            return (
                app.test_client()
                .get("/", query_string={"q": title})
                .get_data(as_text=True)
            )

    def test_empty_search(self, get):
        self.assertNotIn("Novel not found", self.search("  "))
        self.assertIn("Novel not found", self.search("?!"))
        get.assert_not_called()

    def test_missing_novel(self, get):
        get.return_value.status_code = 404
        self.assertIn("Novel not found", self.search("Missing"))

    def test_timeout(self, get):
        get.side_effect = Timeout
        with self.assertLogs(app.logger, level="ERROR"):
            self.assertIn("temporarily unavailable", self.search("Title"))

    def test_chapter_count(self, get):
        page = get.return_value
        page.url = "https://novelphoenix.com/novel/a-story"
        for count, expected in [
            ("1,234", "1234 chapters"),
            ("0", "0 chapters"),
            ("?", None),
        ]:
            page.text = f"""
                <h1 class="novel-title">A Story</h1>
                <div class="header-stats">
                    <span><strong>{count}</strong><small>Chapters</small></span>
                </div>
            """
            html = self.search(" A Story! ")
            self.assertEqual(get.call_args.args[0], page.url)
            self.assertIn("By Unknown", html)
            if expected:
                self.assertIn(expected, html)
            else:
                self.assertNotIn("chapters", html)

    def test_cover(self, get):
        page = get.return_value
        page.url = "https://novelphoenix.com/novel/story"
        title = '<h1 class="novel-title">Story</h1>'
        page.text = title + '<div class="novel-cover"><img data-src="/story.jpg"></div>'
        self.assertIn('src="https://novelphoenix.com/story.jpg"', self.search("Story"))

        page.text = (
            title + '<meta property="og:image" content="//cdn.example/story.jpg">'
        )
        self.assertIn('src="https://cdn.example/story.jpg"', self.search("Story"))

        page.text = title
        self.assertNotIn('alt="Cover of ', self.search("Story"))


def tearDownModule():
    app.extensions["library"].dispose()
