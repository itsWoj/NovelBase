"""Text-only EPUB 3. One sequence drives the spine and the navigation."""

from datetime import datetime, timezone
from html import escape
from importlib.resources import files
from io import BytesIO
from subprocess import run, TimeoutExpired
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from jdk4py import JAVA
from acquisition import Invalid


def page(title, content):
    return f"""<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en"
      xmlns:epub="http://www.idpf.org/2007/ops"><head><title>{title}</title></head>
      <body><h1>{title}</h1>{content}</body></html>"""


def build(title, author, uid, chapters):
    out = BytesIO()
    title, author = escape(title), escape(author)
    manifest = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
    ]
    spine, links = [], []
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", ZIP_STORED)
        z.writestr(
            "META-INF/container.xml",
            """<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
          <rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>""",
        )
        for pos, name, body in chapters:
            key = f"c{pos}"
            label = f"{pos}. {escape(name)}"
            paragraphs = "".join(f"<p>{escape(p)}</p>" for p in body.splitlines())
            z.writestr(key + ".xhtml", page(label, paragraphs))
            manifest.append(
                f'<item id="{key}" href="{key}.xhtml" media-type="application/xhtml+xml"/>'
            )
            spine.append(f'<itemref idref="{key}"/>')
            links.append(f'<li><a href="{key}.xhtml">{label}</a></li>')
        z.writestr(
            "nav.xhtml",
            page("Contents", f'<nav epub:type="toc"><ol>{"".join(links)}</ol></nav>'),
        )
        modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        z.writestr(
            "book.opf",
            f"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book">
        <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="book">{escape(uid)}</dc:identifier><dc:title>{title}</dc:title>
        <dc:creator>{author}</dc:creator><dc:language>en</dc:language>
        <dc:rights>Original NovelFinder demo for local use</dc:rights>
        <meta property="dcterms:modified">{modified}</meta></metadata>
        <manifest>{"".join(manifest)}</manifest><spine>{"".join(spine)}</spine></package>""",
        )
    return out.getvalue()


def validate(data):
    if len(data) > 10_000_000:
        raise Invalid("EPUB exceeds the local size limit.", 413)
    try:
        with NamedTemporaryFile(suffix=".epub") as f:
            f.write(data)
            f.flush()
            jar = files("epubcheck").joinpath("epubcheck.jar")
            result = run(
                [JAVA, "-Xmx256m", "-jar", str(jar), f.name],
                capture_output=True,
                timeout=45,
            )
    except (OSError, TimeoutExpired) as exc:
        raise Invalid("EPUBCheck unavailable. Retry the build.", 503) from exc
    if result.returncode:
        raise Invalid("EPUBCheck rejected this build. No file replaced.", 422)
