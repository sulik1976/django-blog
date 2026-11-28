import requests
from bs4 import BeautifulSoup

URL = "https://tass.ru/politika/28359713"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36"
}

r = requests.get(URL, headers=HEADERS, timeout=10)
r.encoding = "utf-8"
soup = BeautifulSoup(r.text, "html.parser")

print(f"=== URL: {URL} ===\n")

print("=== ТЕГ <article> ===")
article = soup.find("article")
if article:
    print(f"Найден <article>! Длина: {len(article.get_text(strip=True))} симв.")
    print(article.get_text(separator=" ", strip=True)[:500])
else:
    print("Тега <article> нет.")

print("\n=== ВСЕ <p> (топ-10 длинных) ===")
count = 0
for p in soup.find_all("p"):
    txt = p.get_text(separator=" ", strip=True)
    if len(txt) > 30:
        print(f"class={p.get('class')}, text={txt[:80]}...")
        count += 1
        if count >= 10:
            break
if count == 0:
    print("Длинных <p> нет вообще!")

print("\n=== САМЫЕ БОЛЬШИЕ <div> (топ-5) ===")
divs = []
for div in soup.find_all("div"):
    if len(div.find_all("a")) > 10 or len(div.find_all("script")) > 2:
        continue
    txt = div.get_text(separator=" ", strip=True)
    if len(txt) > 100:
        divs.append((len(txt), div.get("class"), txt[:120]))

divs.sort(reverse=True, key=lambda x: x[0])
for length, cls, preview in divs[:5]:
    print(f"[{length} симв.] class={cls}:")
    print(f"  {preview}...")
