"""Inspect the first novel listed on the NovelPhoenix homepage."""

from bs4 import BeautifulSoup

from scrapers import Blocked
from scrapers.novelphoenix import fetch_page, parse_novel


def main():
    home = fetch_page("/")
    home.raise_for_status()
    soup = BeautifulSoup(home.text, "html.parser")
    paths = dict.fromkeys(
        link["href"] for link in soup.select('a[href^="/novel/"]:has(h4.novel-title)')
    )
    print("Total unique novels:", len(paths))
    if not paths:
        return

    response = fetch_page(next(iter(paths)))
    response.raise_for_status()
    print("Novel page:", response.url)
    page = BeautifulSoup(response.text, "html.parser")
    novel = parse_novel(page, response.url)
    if not novel:
        print("Novel title missing.")
        return

    status = page.select_one(".header-stats .ongoing, .header-stats .completed")
    novel["status"] = status.get_text(" ", strip=True) if status else None
    novel["synopsis"] = " ".join(
        paragraph.get_text(" ", strip=True)
        for paragraph in page.select("#info .summary .content > p")
    )
    print(novel)


if __name__ == "__main__":
    try:
        main()
    except Blocked:
        raise SystemExit("NovelPhoenix is disabled.") from None
