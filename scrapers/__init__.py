"""Only explicitly registered, enabled capabilities are available."""

from dataclasses import dataclass
from collections.abc import Callable


class Blocked(Exception):
    pass


class ParseChanged(Exception):
    pass


@dataclass(frozen=True)
class Source:
    lookup: Callable[[str], dict | None]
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


SOURCES = {"fixture": Source(fixture, frozenset({"search", "metadata"}), enabled=True)}


def search(source, title):
    adapter = SOURCES.get(source)
    if (
        not adapter
        or not adapter.enabled
        or not {"search", "metadata"} <= adapter.capabilities
    ):
        raise Blocked
    return adapter.lookup(title)
