"""
Тестирует все источники: RSS + первая статья (текст, обложка).
НЕ сохраняет в БД — только показывает результаты.
"""
import os
import re

import django

# Инициализация Django перед импортом моделей
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import requests
import feedparser
from bs4 import BeautifulSoup
from main.importer import SITES, HEADERS, extract_text, is_photo_caption


def test_source(site_key, config):
    print(f"\n{'='*60}")
    print(f"🌐 {config['name']} ({site_key})")
    print(f"{'='*60}")

    # 1. RSS
    try:
        r = requests.get(config["rss_url"], headers=HEADERS, timeout=10)
        r.raise_for_status()
        feed = feedparser.parse(r.content)
        entries = feed.entries[:1]
        if not entries:
            print(f"  ❌ RSS пустой")
            return {"site": site_key, "rss": False, "text": 0, "cover": False}
        print(f"  ✅ RSS: {len(feed.entries)} новостей")
    except Exception as e:
        print(f"  ❌ RSS ошибка: {e}")
        return {"site": site_key, "rss": False, "text": 0, "cover": False}

    # 2. Первая статья
    entry = entries[0]
    link = entry.get("link", "")
    print(f"  📰 Статья: {entry.get('title', '')[:70]}...")
    print(f"  🔗 URL: {link}")

    try:
        article_resp = requests.get(link, headers=HEADERS, timeout=10)
        article_resp.raise_for_status()
        article_resp.encoding = "utf-8"
        soup = BeautifulSoup(article_resp.text, "html.parser")

        # Текст
        full_text = extract_text(soup, config, entry.get("description", ""))
        full_text = re.sub(r'[ \t]+', ' ', full_text)
        text_len = len(full_text) if full_text else 0

        # Обложка
        cover_url = ""
        tag_name, class_name = config["cover_tag"]
        if tag_name and class_name:
            cover_el = soup.find(tag_name, class_=class_name)
            if cover_el:
                if cover_el.name == "div":
                    img = cover_el.find("img")
                    if img:
                        src = img.get("src") or img.get("data-src")
                        if src:
                            cover_url = requests.compat.urljoin(link, src)
                elif cover_el.name == "img":
                    src = cover_el.get("src") or cover_el.get("data-src")
                    if src:
                        cover_url = requests.compat.urljoin(link, src)

        if not cover_url:
            og = soup.find("meta", property="og:image")
            if og and og.get("content"):
                cover_url = og["content"]

        # Итог
        text_status = "✅" if text_len > 200 else ("⚠️" if text_len > 0 else "❌")
        cover_status = "✅" if cover_url else "❌"

        print(f"  {text_status} Текст: {text_len} символов")
        print(f"  {cover_status} Обложка: {'есть' if cover_url else 'нет'}")

        return {"site": site_key, "rss": True, "text": text_len, "cover": bool(cover_url)}

    except Exception as e:
        print(f"  ❌ Ошибка статьи: {e}")
        return {"site": site_key, "rss": True, "text": 0, "cover": False}


def main():
    results = []
    for site_key, config in SITES.items():
        result = test_source(site_key, config)
        results.append(result)

    # Итоговая таблица
    print(f"\n\n{'='*60}")
    print("📊 ИТОГОВАЯ ТАБЛИЦА")
    print(f"{'='*60}")
    print(f"{'Источник':<20} {'RSS':<8} {'Текст':<12} {'Обложка':<8}")
    print(f"{'-'*60}")
    for r in results:
        rss = "✅" if r["rss"] else "❌"
        text = f"✅ {r['text']}" if r["text"] > 200 else (f"⚠️ {r['text']}" if r["text"] > 0 else "❌ 0")
        cover = "✅" if r["cover"] else "❌"
        print(f"{r['site']:<20} {rss:<8} {text:<12} {cover:<8}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
