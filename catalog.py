"""Source-independent metadata. Chapter bodies never enter the catalog."""

from dataclasses import dataclass
from urllib.parse import urlsplit
from scrapers import CHAPTERS, Blocked, ParseChanged


@dataclass(frozen=True)
class Rights:
    source: str
    catalog: bool
    evidence: str


@dataclass(frozen=True)
class Edition:
    source: str
    key: str
    title: str
    author: str | None
    chapter_count: int | None
    genres: list[str]
    url: str | None
    cover_url: str | None
    chapters: tuple[tuple[str, str], ...]


def describe(rights: Rights, hit: dict) -> Edition:
    url = hit.get("url")
    chapters = ()
    if rights.source == "fixture":
        key = "tide"
        if rights.catalog:
            chapters = tuple((uid, name) for uid, name, _ in CHAPTERS)
    elif rights.source == "novelphoenix":
        if not url or not url.startswith("https://novelphoenix.com/novel/"):
            raise ParseChanged
        key = urlsplit(url).path.removeprefix("/novel/")
        if not key or "/" in key:
            raise ParseChanged
    else:
        raise Blocked
    return Edition(
        rights.source,
        key,
        hit["title"],
        hit.get("author"),
        hit.get("chapter_count"),
        hit.get("genres", []),
        url,
        hit.get("cover_url"),
        chapters,
    )
