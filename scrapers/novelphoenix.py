import re
from urllib import response
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import requests

BASE_URL = "https://novelphoenix.com/"


def novel_search(title: str) -> dict[str, str | int | list] | None:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        return None

    url = urljoin(BASE_URL, f"/novel/{slug}")
    response = requests.get(
        url,
        timeout=15,
        headers={"User-Agent": "NovelFinder/0.1"},
    )

    if response.status_code == 404:
        return None

    response.raise_for_status()
    
    soup = BeautifulSoup(response.text, "html.parser")
    title_element = soup.select_one("h1.novel-title")
    title_name = title_element.get_text(" ", strip=True) if title_element else None

    author_element = soup.select_one('.author [itemprop="author"]')
    author = author_element.get_text(" ", strip=True) if author_element else None

    chapters_element = soup.select_one(
    '.header-stats span:has(> small:-soup-contains("Chapters")) > strong'
)
    chapter_count = (
        int(chapters_element.get_text(strip=True).replace(",", ""))
        if chapters_element else None
    )

    genres = [
        link.get_text(" ", strip=True)
        for link in soup.select(".categories ul a.property-item")
    ]

    return {
        "title": title_name,
        "author": author,
        "chapter_count": chapter_count,
        "genres": genres,
        "url": response.url,
    }



