from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
from app import create_app
from scrapers import TITLE


class WebTests(TestCase):
    def setUp(self):
        self.app = create_app(
            {"DATABASE": ":memory:", "SOURCE": "novelphoenix", "TESTING": True}
        )
        self.addCleanup(self.app.extensions["library"].dispose)
        self.client = self.app.test_client()
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("unexpected network"),
            )
        )

    def sample(self):
        page = self.client.get(
            "/search", query_string={"q": TITLE, "source": "fixture"}
        )
        soup = BeautifulSoup(page.data, "html.parser")
        return soup.select_one('a[href^="/editions/"]')["href"], {
            x["name"]: x["value"] for x in soup.select("input[type=hidden]")
        }

    def test_save(self):
        self.assertIn("library is empty", self.client.get("/library").text)
        url, data = self.sample()
        self.assertIn("Low Water", self.client.get(url).text)
        paths = []
        for _ in range(2):
            r = self.client.post("/library", data=data)
            self.assertEqual(r.status_code, 303)
            paths.append(r.location)
        self.assertEqual(paths[0], paths[1])
        self.assertEqual(self.client.get("/library").text.count(TITLE), 1)
        self.assertIn("Turning", self.client.get(paths[0]).text)
        self.assertEqual(self.client.get("/library/999").status_code, 404)

    def test_token(self):
        url, data = self.sample()
        self.assertEqual(
            self.app.test_client().post("/library", data=data).status_code, 403
        )
        self.assertEqual(
            self.client.post("/library", data=dict(data, token="bad")).status_code, 400
        )
        with patch("time.time", return_value=2200000000):
            self.assertEqual(self.client.get(url).status_code, 400)
        self.assertIn("library is empty", self.client.get("/library").text)

    def test_kill_switch(self):
        url, data = self.sample()
        path = self.client.post("/library", data=data).location
        cmd = self.app.test_cli_runner()
        result = cmd.invoke(args=["source", "fixture", "off"])
        self.assertEqual(result.exit_code, 0, result.exception)
        for page in (url, path, "/?source=fixture&q=test", "/?source=unknown&q=a"):
            self.assertEqual(self.client.get(page).status_code, 403)
        self.assertEqual(self.client.post("/library", data=data).status_code, 403)
        self.assertNotIn(TITLE, self.client.get("/library").text)
        self.assertEqual(cmd.invoke(args=["source", "fixture", "on"]).exit_code, 0)
        self.assertIn(TITLE, self.client.get(path).text)

    def test_metadata_label(self):
        with patch(
            "app.search",
            return_value=dict(
                title="River",
                url="https://novelphoenix.com/novel/river",
                chapter_count=0,
            ),
        ):
            r = self.client.get("/?q=River")
            self.assertIn("Metadata only", r.text)
            self.assertIn("0 chapters", r.text)
            self.assertNotIn("Low Water", r.text)
        self.assertEqual(
            self.client.get("/?q=a&source=fixture&source=fixture").status_code, 400
        )

    def test_offline_mode_is_enforced(self):
        with patch.dict(self.app.config, SOURCE="fixture"):
            self.assertEqual(
                self.client.get("/?source=novelphoenix&q=River").status_code, 403
            )

    def test_failure(self):
        from sqlalchemy.exc import SQLAlchemyError

        _, data = self.sample()
        with (
            patch("library.save", side_effect=SQLAlchemyError("private detail")),
            self.assertLogs(self.app.logger, level="ERROR"),
        ):
            r = self.client.post("/library", data=data)
            self.assertEqual(r.status_code, 503)
            self.assertNotIn("private detail", r.text)
        self.assertIn("library is empty", self.client.get("/library").text)

    def test_shared_after_restart(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        path = Path(self.enterContext(TemporaryDirectory())) / "library.sqlite"
        conf = {"DATABASE": path, "SOURCE": "fixture"}
        first = create_app(conf)
        self.client = first.test_client()
        _, data = self.sample()
        location = self.client.post("/library", data=data).location
        first.extensions["library"].dispose()
        restarted = create_app(conf)
        self.addCleanup(restarted.extensions["library"].dispose)
        second = restarted.test_client()
        third = restarted.test_client()
        for client in (second, third):
            self.assertIn(TITLE, client.get("/library").text)
            self.assertIn("Low Water", client.get(location).text)

    def range_form(self):
        _, data = self.sample()
        page = self.client.post("/library", data=data, follow_redirects=True)
        form = BeautifulSoup(page.text, "html.parser").select_one("form.range")
        return form["action"], dict(
            first="1", last="3", **{x["name"]: x["value"] for x in form.select("input")}
        )

    def test_range_flow(self):
        import worker

        path, data = self.range_form()
        self.assertEqual(
            self.client.post(path, data=dict(data, csrf="wrong")).status_code, 403
        )
        self.assertEqual(
            self.client.post(path, data=dict(data, first="4")).status_code, 400
        )
        self.assertEqual(
            self.client.post(path, data=dict(data, version="bad")).status_code, 409
        )
        r = self.client.post(path, data=data, follow_redirects=True)
        self.assertIn("Cancel job", r.text)
        self.assertIn("Queued", r.text)
        self.assertEqual(self.client.post("/jobs/1/cancel").status_code, 403)
        r = self.client.post("/jobs/1/cancel", data=data, follow_redirects=True)
        self.assertIn("Cancelled", r.text)
        path, data = self.range_form()
        self.client.post(path, data=data)
        db = self.app.extensions["library"]
        with patch("worker.fetch", return_value="<script>no</script>"):
            worker.step(db)
        worker.step(db)
        worker.step(db)
        page = self.client.get("/library/1").text
        self.assertIn("Partial", page)
        self.assertIn("Invalid chapter text", page)
        self.assertIn("2 of 3 available", page)

    def test_progress(self):
        import worker
        import time

        path, data = self.range_form()
        self.client.post(path, data=data)
        db = self.app.extensions["library"]

        def status():
            return self.client.get("/jobs/1").text

        self.assertEqual(self.client.get("/jobs/9").status_code, 404)
        now = time.time()
        with patch("acquisition.time.time", return_value=now + 12):
            self.assertIn("python worker.py", status())
        task = worker.claim(db, now)
        self.assertIn("Processing chapter 1", status())
        with patch("acquisition.time.time", return_value=now + 31):
            self.assertIn("lease expired", status())
        worker.finish(db, task, now, failure="Temporary source error", retry=True)
        self.assertIn("Retry in", status())
        self.client.post("/jobs/1/cancel", data=data)
        page = status()
        self.assertIn("Cancelled", page)
        self.assertIn("Temporary source error", page)
        self.assertNotIn("data-active", page)
        self.assertIsNone(worker.claim(db, now + 35))

    def test_block_job(self):
        path, data = self.range_form()
        self.client.post(path, data=data)
        runner = self.app.test_cli_runner()
        for state in ["off", "on"]:
            self.assertEqual(
                runner.invoke(args=["source", "fixture", state]).exit_code, 0
            )
        self.assertIn("Blocked", self.client.get("/library/1").text)

    def test_live_denies_acquisition(self):
        with patch(
            "app.search",
            return_value=dict(
                title="River",
                url="https://novelphoenix.com/novel/river",
                chapter_count=500,
            ),
        ):
            r = self.client.get("/?q=River")
            soup = BeautifulSoup(r.text, "html.parser")
            page = self.client.post(
                "/library",
                data={x["name"]: x["value"] for x in soup.select("input[type=hidden]")},
                follow_redirects=True,
            )
        self.assertNotIn("Save chapters", page.text)
        _, data = self.range_form()
        self.assertEqual(
            self.client.post("/library/1/jobs", data=data).status_code, 403
        )

    def test_book_flow(self):
        import worker

        path, data = self.range_form()
        book = path.removesuffix("jobs") + "epub"
        remove = path.removesuffix("jobs") + "remove"
        self.assertEqual(self.client.post(book).status_code, 403)
        self.assertEqual(self.client.get(book).status_code, 404)
        self.client.post(path, data=dict(data, last="1"))
        self.assertEqual(
            self.client.post(remove, data=dict(data, confirm="yes")).status_code, 409
        )
        worker.step(self.app.extensions["library"])
        self.assertEqual(self.client.post(book, data=data).status_code, 409)
        page = self.client.post(
            book, data=dict(data, partial="yes"), follow_redirects=True
        )
        self.assertIn("Download EPUB", page.text)
        self.assertIn("Missing 2, 3", page.text)
        download = self.client.get(book)
        self.assertEqual(download.mimetype, "application/epub+zip")
        self.assertTrue(download.data.startswith(b"PK"))
        self.assertEqual(self.client.post(remove, data=data).status_code, 400)
        self.assertEqual(
            self.client.post(remove, data=dict(data, confirm="yes")).status_code, 303
        )
        self.assertEqual(self.client.get(book).status_code, 404)
