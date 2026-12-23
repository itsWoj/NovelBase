import re
import requests
from urllib.parse import urljoin, urlsplit

from . import Blocked, ParseChanged
from bs4 import BeautifulSoup

BASE_URL = "https://novelphoenix.com"
Novel = dict[str, str | int | list[str] | None]


def metadata_request(url, **options):
    if not re.fullmatch(re.escape(BASE_URL) + r"/novel/[a-z0-9-]{1,200}", url):
        raise Blocked
    with requests.get(url, stream=True, **options) as response:
        if response.status_code == 404:
            return response
        response.raise_for_status()
        if (
            response.status_code != 200
            or response.headers.get("Content-Type", "").split(";")[0].lower()
            != "text/html"
        ):
            raise ParseChanged
        body = bytearray()
        for chunk in response.iter_content(65536):
            body.extend(chunk)
            if len(body) > 4 * 1024 * 1024:
                raise ParseChanged
        response._content = bytes(body)
        return response


def fetch_page(path, *, transport=None):
    """Require explicit transport so standalone diagnostics remain blocked."""
    if transport is None:
        raise Blocked
    return transport(
        BASE_URL + path,
        timeout=15,
        headers={"User-Agent": "NovelFinder/0.1"},
        allow_redirects=False,
    )


def cover_url(soup: BeautifulSoup, page_url: str) -> str | None:
    for selector in (
        ".novel-cover img, .cover img, img[itemprop='image']",
        "meta[property='og:image'], meta[name='twitter:image']",
    ):
        image = soup.select_one(selector)
        if image:
            for attr in ("data-src", "data-original", "src", "content"):
                source = image.get(attr)
                if source:
                    try:
                        url = urljoin(page_url, source.strip())
                        parsed = urlsplit(url)
                        if parsed.scheme != "https" or not parsed.hostname:
                            continue
                    except ValueError:
                        continue
                    # Only resolved HTTPS media in diagnostic results.
                    return url
    return None


def parse_novel(soup: BeautifulSoup, page_url: str) -> Novel | None:
    def text(selector: str) -> str:
        element = soup.select_one(selector)
        return element.get_text(" ", strip=True) if element else ""

    title = text("h1.novel-title")
    if not title:
        raise ParseChanged

    chapters = text(
        '.header-stats span:has(> small:-soup-contains("Chapters")) > strong'
    ).replace(",", "")
    return {
        "title": title,
        "cover_url": cover_url(soup, page_url),
        "author": text('.author [itemprop="author"]') or text(".author a") or None,
        "chapter_count": int(chapters)
        if len(chapters) <= 12 and chapters.isdecimal()
        else None,
        "genres": [
            link.get_text(" ", strip=True)
            for link in soup.select(".categories a.property-item")
        ],
    }


def novel_search(title: str, *, transport=None) -> Novel | None:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        return None

    response = fetch_page(f"/novel/{slug}", transport=transport)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    if response.url != BASE_URL + "/novel/" + slug or response.is_redirect is True:
        raise ParseChanged

    novel = parse_novel(BeautifulSoup(response.text, "html.parser"), response.url)
    if novel:
        novel["url"] = response.url
    return novel
