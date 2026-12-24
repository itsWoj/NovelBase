from unittest import TestCase
from unittest.mock import Mock, patch
from requests import Response
from app import create_app
from scrapers import TITLE, CHAPTERS, Blocked, Source, SOURCES, search
from scrapers.novelphoenix import novel_search, BASE_URL
import sreaper


app = create_app({"DATABASE": ":memory:"})


class OfflineTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(app.config, SOURCE="fixture"))
        self.enterContext(patch.dict(SOURCES, novelphoenix=Source(Mock(), frozenset())))
        self.client = app.test_client()
        network = patch("socket.socket.connect", side_effect=AssertionError("network"))
        self.connect = network.start()
        self.addCleanup(network.stop)

    def test_demo(self):
        self.assertIn(TITLE, self.client.get("/").text)
        html = self.client.get("/", query_string={"q": " " + TITLE.upper() + " "}).text
        for text in ("3 chapters", "NovelFinder demo", "Fantasy", "<h2>" + TITLE):
            self.assertIn(text, html)
        self.assertNotIn("https://", html)
        self.assertEqual([c[0] for c in CHAPTERS], ["tide-1", "tide-2", "tide-3"])
        self.assertTrue(all(t and b for _, t, b in CHAPTERS))

    def test_demo_recovery(self):
        from bs4 import BeautifulSoup

        for path in ("/", "/?q=Shadow+Slave"):
            page = self.client.get(path)
            self.assertIn("Only one title is available", page.text)
            link = BeautifulSoup(page.data, "html.parser").select_one("nav a")
            self.assertEqual(link.text, TITLE)
            self.assertIn("3 chapters", self.client.get(link["href"]).text)

    def test_invalid(self):
        with patch("app.search") as lookup:
            for q in ["x" * 201, "\x00", "a\nb", ["a", "b"]]:
                r = self.client.get("/", query_string={"q": q})
                self.assertEqual(r.status_code, 400)
                self.assertIn('role="alert"', r.text)
            lookup.assert_not_called()
        self.assertEqual(
            self.client.get("/", query_string={"q": "a" * 200}).status_code, 200
        )

    def test_empty_and_escape(self):
        self.assertNotIn("Novel not found", self.client.get("/?q=%20").text)
        r = self.client.get("/", query_string={"q": "海<script>"})
        self.assertIn("Novel not found", r.text)
        self.assertIn("海&lt;script&gt;", r.text)
        self.assertNotIn("<script>", r.text)

    def test_denied(self):
        lookup = Mock()
        for name in ("missing", "novelphoenix", None):
            with patch.dict(app.config, SOURCE=name):
                self.assertEqual(self.client.get("/?q=a").status_code, 403)
        for s in (
            Source(lookup, frozenset({"search", "metadata"})),
            Source(lookup, frozenset({"search"}), True),
        ):
            with patch.dict(SOURCES, fixture=s), self.assertRaises(Blocked):
                search("fixture", TITLE)
        lookup.assert_not_called()
        with self.assertRaises(Blocked):
            novel_search("story")
        with self.assertRaises(Blocked):
            sreaper.main()
        self.connect.assert_not_called()

    def page(self, code, body="", url=BASE_URL + "/novel/story"):
        response = Response()
        response.status_code = code
        response.url = url
        response._content = body.encode()
        with patch(
            "app.search",
            side_effect=lambda _, q: novel_search(
                q, transport=Mock(return_value=response)
            ),
        ):
            return self.client.get("/?q=Story")

    def test_failure_states(self):
        self.assertIn("Novel not found", self.page(404).text)
        for body in ("", '<h1 class="novel-title"> </h1>'):
            r = self.page(200, body)
            self.assertEqual(r.status_code, 502)
            self.assertIn("format changed", r.text)
        for code in (429, 500, 503):
            with self.assertLogs(app.logger, level="ERROR"):
                self.assertEqual(self.page(code).status_code, 503)
        self.assertEqual(self.page(200, url="https://example.org").status_code, 502)

    def test_metadata(self):
        for src in ["javascript:alert(1)", "https://[bad", "http://example.org"]:
            body = f"""<h1 class="novel-title">Story</h1><div class="author"><a>Alice</a></div>
            <div class="categories"><a class="property-item">Mystery</a></div>
            <div class="cover"><img src="{src}"></div>
            <div class="header-stats"><span><strong>{"9" * 5000}</strong><small>Chapters</small></span></div>"""
            r = self.page(200, body)
            self.assertEqual(r.status_code, 200)
            self.assertIn("By Alice", r.text)
            self.assertIn("Mystery", r.text)
            self.assertNotIn("Cover of", r.text)
            self.assertNotIn("chapters", r.text)


class LiveTests(TestCase):
    @patch("requests.get")
    def test_metadata(self, get):
        from contextlib import nullcontext

        r = Response()
        r.status_code = 200
        r.url = BASE_URL + "/novel/river"
        r.headers = {"Content-Type": "text/html"}
        r.iter_content = Mock(return_value=[b'<h1 class="novel-title">River</h1>'])
        get.return_value = nullcontext(r)
        with patch.dict(app.config, SOURCE="novelphoenix"):
            client = app.test_client()
            self.assertIn("View on NovelPhoenix", client.get("/?q=River").text)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            r.status_code = 302
            self.assertEqual(client.get("/?q=River").status_code, 502)
            r.status_code = 200
            r.headers["Content-Type"] = "application/pdf"
            self.assertEqual(client.get("/?q=River").status_code, 502)


def tearDownModule():
    app.extensions["library"].dispose()
