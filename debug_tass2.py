import json
import re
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
html = r.text

print(f"=== Длина HTML: {len(html)} символов ===\n")

# 1. JSON-LD
print("=== JSON-LD (<script type='application/ld+json'>) ===")
soup = BeautifulSoup(html, "html.parser")
ld_scripts = soup.find_all("script", type="application/ld+json")
print(f"Найдено JSON-LD блоков: {len(ld_scripts)}")
for i, script in enumerate(ld_scripts, 1):
    try:
        data = json.loads(script.string)
        print(f"\n--- Блок {i} ---")
        print(f"@type: {data.get('@type')}")
        if data.get('@type') == 'NewsArticle' or 'articleBody' in data:
            body = data.get('articleBody', '')
            headline = data.get('headline', '')
            print(f"headline: {headline[:100]}")
            print(f"articleBody длина: {len(body)}")
            print(f"articleBody: {body[:300]}...")
        else:
            print(json.dumps(data, ensure_ascii=False)[:300])
    except Exception as e:
        print(f"Ошибка парсинга: {e}")

# 2. Поиск ключевых слов в HTML
print("\n=== Поиск ключевых слов в HTML ===")
for keyword in ["__NUXT__", "__NEXT_DATA__", "__INITIAL_STATE__", "articleBody", "news-content__text", "text-block"]:
    count = html.count(keyword)
    print(f"  '{keyword}': {count} раз")

# 3. Поиск API-эндпоинтов в HTML
print("\n=== Возможные API в HTML ===")
api_patterns = re.findall(r'["\'](https?://[^"\']*api[^"\']*)["\']', html)
for api in set(api_patterns[:10]):
    print(f"  {api}")

# 4. Проверка через User-Agent Googlebot (некоторые сайты отдают SSR для ботов)
print("\n=== Проверка с User-Agent Googlebot ===")
r2 = requests.get(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}, timeout=10)
r2.encoding = "utf-8"
soup2 = BeautifulSoup(r2.text, "html.parser")
long_ps = [p.get_text(strip=True) for p in soup2.find_all("p") if len(p.get_text(strip=True)) > 30]
print(f"Найдено длинных <p> с Googlebot: {len(long_ps)}")
for p in long_ps[:3]:
    print(f"  {p[:100]}...")
