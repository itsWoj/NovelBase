
# import requests
# from bs4 import BeautifulSoup





# # print(link.prettify())


# # # Find links on the homepage and add to a disctionary
# # novels = {}

# # novel_links = soup.find_all("a", href=True)

# # for link in novel_links:
# #     if link["href"].startswith("/novel/"):
# #         novels[link["href"]] = link.get_text(" ", strip=True)

# #         title_element = link.find("h4", class_="novel-title")
# #         if title_element:
# #             title = title_element.get_text(" ", strip=True)

# #         rating_element = link.find("span", class_="badge")
# #         if rating_element:
# #             rating = rating_element.get_text(" ", strip=True)
# #         else:
# #             rating = None
        
# #         # Store the information
# #         novels[link["href"]] = {
# #             "title": title,
# #             "rating": rating
# #             }
# # for url, info in novels.items():
# #     print(f"{info['title']} -> {url} (Rating: {info['rating']})")






# response = requests.get(
#     url,
#     timeout=15,
#     headers={"User-Agent": "NovelFinder/0.1"}
# )



# # Find links on the homepage
# links = soup.find_all("a", href=True)

# for link in links[:40]:
#     title = link.get_text(" ", strip=True)
#     href = link["href"]

#     if title:
#         print(f"{title} -> {href}")


# # Find links that point to novel pages
# novel_links = soup.find_all(
#     "a",
#     href=True
# )

# for link in novel_links:
#     href = link["href"]
#     title = link.get_text(" ", strip=True)

#     if href.startswith("/novel/") and title:
#         print(f"{title} -> {href}")



# novels = {}

# for link in soup.find_all("a", href=True):
#     href = link["href"]
#     title = link.get_text(" ", strip=True)

#     if href.startswith("/novel/") and title:
#         novels[href] = title

# for url, title in novels.items():
#     print(f"{title} -> {url}")

# print(f"\nTotal unique novels: {len(novels)}")



# # Find a novel link that starts with a rating
# for link in soup.find_all("a", href=True):
#     title = link.get_text(" ", strip=True)

#     if (
#         link["href"].startswith("/novel/")
#         and len(title) > 2
#         and title[0].isdigit()
#         and "." in title[:4]
#     ):
#         print(link.prettify())
#         break


# n=0
# for url, title in novels.items():
#     n += 1
#     print(f"Title {n}: {title} -> Link: {url}")

# print(f"\nTotal unique novels: {len(novels)}")



# novels = {}

# for link in soup.find_all("a", href=True):
#     if link["href"].startswith("/novel/"):

#         # Extract the novel title
#         title_element = link.find("h4", class_="novel-title")
#         if title_element:
#             title = title_element.get_text(" ", strip=True)
#         else:
#             continue

#         # Extract the rating
#         rating_element = link.find("span", class_="badge")
#         if rating_element:
#             rating = rating_element.get_text(" ", strip=True)
#         else:
#             rating = None

#         # Store the information
#         novels[link["href"]] = {
#             "title": title,
#             "rating": rating
#         }

# for url, details in novels.items():
#     print(
#         f"Title: {details['title']} | "
#         f"Rating: {details['rating']} | "
#         f"URL: {url}"
#     )

# print(f"\nTotal unique novels: {len(novels)}")



# # Inspect the title
# title_element = novel_soup.select_one("h1.novel-title")

# if title_element:
#     print("Title:", title_element.get_text(" ", strip=True))

# # Inspect the author
# author_element = novel_soup.select_one("div.author a")

# if author_element:
#     print("Author:", author_element.get_text(" ", strip=True))





# import requests
# from bs4 import BeautifulSoup





# # print(link.prettify())



# response = requests.get(
#     url,
#     timeout=15,
#     headers={"User-Agent": "NovelFinder/0.1"}
# )



# # Find links on the homepage
# links = soup.find_all("a", href=True)

# for link in links[:40]:
#     title = link.get_text(" ", strip=True)
#     href = link["href"]

#     if title:
#         print(f"{title} -> {href}")


# # Find links that point to novel pages
# novel_links = soup.find_all(
#     "a",
#     href=True
# )

# for link in novel_links:
#     href = link["href"]
#     title = link.get_text(" ", strip=True)

#     if href.startswith("/novel/") and title:
#         print(f"{title} -> {href}")



# novels = {}

# for link in soup.find_all("a", href=True):
#     href = link["href"]
#     title = link.get_text(" ", strip=True)

#     if href.startswith("/novel/") and title:
#         novels[href] = title

# for url, title in novels.items():
#     print(f"{title} -> {url}")

# print(f"\nTotal unique novels: {len(novels)}")



# # Find a novel link that starts with a rating
# for link in soup.find_all("a", href=True):
#     title = link.get_text(" ", strip=True)

#     if (
#         link["href"].startswith("/novel/")
#         and len(title) > 2
#         and title[0].isdigit()
#         and "." in title[:4]
#     ):
#         print(link.prettify())
#         break


# n=0
# for url, title in novels.items():
#     n += 1
#     print(f"Title {n}: {title} -> Link: {url}")

# print(f"\nTotal unique novels: {len(novels)}")



# novels = {}

# for link in soup.find_all("a", href=True):
#     if link["href"].startswith("/novel/"):

#         # Extract the novel title
#         title_element = link.find("h4", class_="novel-title")
#         if title_element:
#             title = title_element.get_text(" ", strip=True)
#         else:
#             continue

#         # Extract the rating
#         rating_element = link.find("span", class_="badge")
#         if rating_element:
#             rating = rating_element.get_text(" ", strip=True)
#         else:
#             rating = None

#         # Store the information
#         novels[link["href"]] = {
#             "title": title,
#             "rating": rating
#         }

# for url, details in novels.items():
#     print(
#         f"Title: {details['title']} | "
#         f"Rating: {details['rating']} | "
#         f"URL: {url}"
#     )

# print(f"\nTotal unique novels: {len(novels)}")



import re
from urllib.parse import urljoin

import requests

BASE_URL = "https://novelphoenix.com/"


def find_novel(title):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        raise ValueError("Enter a novel title.")

    url = urljoin(BASE_URL, f"/novel/{slug}")
    response = requests.get(url, timeout=15)

    if response.status_code == 404:
        return None

    response.raise_for_status()
    return response.url