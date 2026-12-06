
import requests
from bs4 import BeautifulSoup

url = "https://novelphoenix.com/"


response = requests.get(
    url,
    timeout=15,
    headers={"User-Agent": "NovelFinder/0.1"}
)
response.raise_for_status()

print("Status:", response.status_code)
print("URL:", response.url)
print("Content type:", response.headers.get("Content-Type"))

soup = BeautifulSoup(response.text, "html.parser")


novels = {}

for link in soup.find_all("a", href=True):
    if link["href"].startswith("/novel/"):

        # Extract the novel title
        title_element = link.find("h4", class_="novel-title")
        if title_element:
            title = title_element.get_text(" ", strip=True)
        else:
            continue


        # Store the information
        novels[link["href"]] = {
            "title": title,
        }

print(f"\nTotal unique novels: {len(novels)}")


# Choose the first novel we collected
novel_path = next(iter(novels))

# Build the full URL
novel_url = requests.compat.urljoin("https://novelphoenix.com/", novel_path)

# Fetch the novel's page
novel_response = requests.get(
    novel_url,
    timeout=15,
    headers={"User-Agent": "NovelFinder/0.1"}
)

novel_response.raise_for_status()

# Parse the page HTML
novel_soup = BeautifulSoup(novel_response.text, "html.parser")

print("\nNovel page:", novel_url)
print("Page title:", novel_soup.title.get_text(strip=True) if novel_soup.title else "No title")

# Inspect the title
title_element = novel_soup.select_one("h1.novel-title")

if title_element:
    print("Title:", title_element.get_text(" ", strip=True))

# Inspect the author
author_element = novel_soup.select_one("div.author a")

if author_element:
    print("Author:", author_element.get_text(" ", strip=True))



# Extract chapter count
chapter_element = novel_soup.select_one(
    ".header-stats span:first-child strong"
)

chapter_count = (
    chapter_element.get_text(" ", strip=True)
    if chapter_element else None
)

# Extract publication status
status_element = novel_soup.select_one(
    ".header-stats .ongoing, .header-stats .completed"
)

status = (
    status_element.get_text(" ", strip=True)
    if status_element else None
)

# Extract genres
genre_elements = novel_soup.select(
    "#novel .categories a.property-item"
)

genres = [
    genre.get_text(" ", strip=True)
    for genre in genre_elements
]

# Extract synopsis
summary_paragraphs = novel_soup.select(
    "#info .summary .content > p"
)

synopsis = " ".join(
    paragraph.get_text(" ", strip=True)
    for paragraph in summary_paragraphs
)


novel_data = {
    "title": title_element.get_text(" ", strip=True),
    "author": author_element.get_text(" ", strip=True),
    "chapter_count": chapter_count,
    "status": status,
    "genres": genres,
    "synopsis": synopsis
}

print(novel_data)