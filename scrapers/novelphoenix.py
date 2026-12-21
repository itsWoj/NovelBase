import re
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://novelphoenix.com"
Novel = dict[str, str | int | list[str] | None]


def fetch_page(path: str) -> requests.Response:
    return requests.get(
        BASE_URL + path, timeout=15, headers={"User-Agent": "NovelFinder/0.1"}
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
                    url = urljoin(page_url, source.strip())
                    if urlsplit(url).scheme in {"http", "https"}:
                        return url
    return None


def parse_novel(soup: BeautifulSoup, page_url: str) -> Novel | None:
    def text(selector: str) -> str:
        element = soup.select_one(selector)
        return element.get_text(" ", strip=True) if element else ""

    title = text("h1.novel-title")
    if not title:
        return None

    chapters = text(
        '.header-stats span:has(> small:-soup-contains("Chapters")) > strong'
    ).replace(",", "")
    return {
        "title": title,
        "cover_url": cover_url(soup, page_url),
        "author": text('.author [itemprop="author"]') or text(".author a") or None,
        "chapter_count": int(chapters) if chapters.isdecimal() else None,
        "genres": [
            link.get_text(" ", strip=True)
            for link in soup.select(".categories a.property-item")
        ],
    }


def novel_search(title: str) -> Novel | None:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        return None

    response = fetch_page(f"/novel/{slug}")
    if response.status_code == 404:
        return None
    response.raise_for_status()

    novel = parse_novel(BeautifulSoup(response.text, "html.parser"), response.url)
    if novel:
        novel["url"] = response.url
    return novel
