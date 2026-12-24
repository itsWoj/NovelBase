"""Only explicitly registered, enabled capabilities are available."""

from dataclasses import dataclass
from typing import Protocol


class Lookup(Protocol):
    def __call__(self, title: str, /) -> dict | None: ...


class Blocked(Exception):
    pass


class ParseChanged(Exception):
    pass


@dataclass(frozen=True)
class Source:
    lookup: Lookup
    capabilities: frozenset[str]
    enabled: bool = False


TITLE = "The Clockwork Estuary"
CHAPTERS = (
    ("tide-1", "Low Water", "Mira found a brass minute hand in the mud."),
    ("tide-2", "Turning", "She fitted it to the pier and the bay ticked twice."),
    ("tide-3", "Home", "At midnight the tide returned her missing boat."),
)


def fixture(title):
    if title.casefold() == TITLE.casefold():
        return dict(
            title=TITLE,
            author="NovelFinder demo",
            chapter_count=len(CHAPTERS),
            genres=["Fantasy"],
        )
    return None


def live_metadata(title):
    from .novelphoenix import novel_search, metadata_request

    result = novel_search(title, transport=metadata_request)
    if result and not (result.get("cover_url") or "").startswith(
        "https://novelphoenix.com/"
    ):
        result["cover_url"] = None
    return result


GRANTS = frozenset({"search", "metadata"})
SOURCES = {
    "fixture": Source(
        fixture, GRANTS | {"catalog", "fetch_text", "store_text"}, enabled=True
    ),
    "novelphoenix": Source(live_metadata, GRANTS, enabled=True),
}


def search(source, title):
    adapter = SOURCES.get(source)
    if (
        not adapter
        or not adapter.enabled
        or not {"search", "metadata"} <= adapter.capabilities
    ):
        raise Blocked
    return adapter.lookup(title)
