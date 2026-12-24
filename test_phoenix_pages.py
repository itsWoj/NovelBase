"""Invented documents only. No network provider is registered by these tests."""

import secrets
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from bs4 import BeautifulSoup
import acquisition as aq
import catalog
import epub
import exports
import library
import worker
from scrapers.novelphoenix import (
    BASE_URL,
    ParseChanged,
    parse_catalog,
    parse_novel,
    chapter_html,
)

URL = BASE_URL + "/novel/sundial"


def html(s):
    return BeautifulSoup(s, "html.parser")


def listing(*nums):
    links = "".join(
        f'<li><a href="{URL}/c{n}"><span class="chapter-no">Chapter {n}</span><span class="chapter-title">{title}</span></a></li>'
        for n, title in nums
    )
    return html(
        f'<select aria-label="Chapter range"><option value="?page=2">Next</option></select><ul class="chapter-list">{links}</ul>'
    )


class PhoenixPages(TestCase):
    def test_incomplete(self):
        first = listing((1, "Day"))
        for pages in (
            [first],
            [first, listing()],
            [first, listing((1, "Night"))],
            [first, listing((3, "Night"))],
        ):
            with self.subTest(size=len(pages)), self.assertRaises(ParseChanged):
                parse_catalog(pages, URL, 3)
        for body in ("<p>Missing</p>", '<div id="content"> </div>'):
            with self.assertRaises(ParseChanged):
                chapter_html(html(body))

    def test_three_chapters(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("network"))
        )
        info = parse_novel(
            html("""<h1 class="novel-title">Sundial</h1><div class="author"><a>Ray</a></div>
        <div class="cover"><img src="/sun.jpg"></div>
        <div class="header-stats"><span><strong>3</strong><small>Chapters</small></span></div>"""),
            URL,
        )
        self.assertEqual(
            (info["title"], info["author"], info["cover_url"], info["chapter_count"]),
            ("Sundial", "Ray", BASE_URL + "/sun.jpg", 3),
        )
        second = (2, "Chapter 2 Noon")
        pages = [listing((1, "Dawn"), second), listing(second, (3, "Dusk"))]
        rows = parse_catalog(pages, URL, info["chapter_count"])
        bodies = {
            URL + f"/c{i}": html(f'<div id="content"><p>Hour {i}</p></div>')
            for i in range(1, 4)
        }
        bodies[URL + "/c1"] = html(
            '<div class="chapter-content"><p>Hour 1</p><script>bad</script></div>'
        )
        # Inject invented rows only into the isolated test catalog.
        sample = [(url, title, None) for url, title in rows]
        for module in (aq, catalog):
            self.enterContext(patch.object(module, "CHAPTERS", sample))
        db = library.connect(":memory:")
        self.addCleanup(db.dispose)
        with db.connect() as c:
            rights = library.rights(c, "fixture")
        item = library.save(db, catalog.describe(rights, info))
        version = aq.overview(db, item)[0].version
        with patch(
            "worker.fetch", side_effect=lambda key: chapter_html(bodies[key])
        ) as fetch:
            for first, last in [("2", "3"), ("1", "3"), ("1", "3")]:
                aq.enqueue(db, item, first, last, version, secrets.token_hex(16))
                for _ in range(int(last) - int(first) + 1):
                    self.assertTrue(worker.step(db))
            self.assertEqual(fetch.call_count, 3)
        with db.connect() as c:
            _, missing, stored = exports.snapshot(c, item)
        self.assertEqual(missing, [])
        names = ["Chapter 1 Dawn", "Chapter 2 Noon", "Chapter 3 Dusk"]
        self.assertEqual(stored, [(i, t, f"Hour {i}") for i, t in enumerate(names, 1)])
        data = epub.build(info["title"], info["author"], "urn:test:sundial", stored)
        epub.validate(data)
        with ZipFile(BytesIO(data)) as book:
            self.assertEqual(
                [n for n in book.namelist() if n.startswith("c")],
                ["c1.xhtml", "c2.xhtml", "c3.xhtml"],
            )
            for i, title in enumerate(names, 1):
                self.assertIn(title.encode(), book.read(f"c{i}.xhtml"))
