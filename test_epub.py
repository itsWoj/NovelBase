from io import BytesIO
from unittest import TestCase
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import epub
from acquisition import Invalid


class PackageTests(TestCase):
    def test_package(self):
        data = epub.build(
            "Book & Co",
            "Author",
            "urn:test:fixture",
            [(1, "A & B", "<script>test</script>"), (3, "End", "最後")],
        )
        epub.validate(data)
        with ZipFile(BytesIO(data)) as z:
            self.assertEqual(z.namelist()[0], "mimetype")
            self.assertEqual(z.getinfo("mimetype").compress_type, 0)
            nav = ET.fromstring(z.read("nav.xhtml"))
            self.assertEqual(
                [a.text for a in nav.findall(".//{*}a")], ["1. A & B", "3. End"]
            )
            self.assertNotIn(b"<script>", z.read("c1.xhtml"))
            self.assertEqual(
                [
                    e.get("idref")
                    for e in ET.fromstring(z.read("book.opf")).findall(".//{*}itemref")
                ],
                ["c1", "c3"],
            )

    def test_bad_zip(self):
        with self.assertRaises(Invalid):
            epub.validate(b"invalid")
