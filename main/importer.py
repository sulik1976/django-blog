import re
import time
import uuid
import feedparser
import requests
from bs4 import BeautifulSoup
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from .models import Post, Category, Tag
from .text_to_markdown import text_to_markdown

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
}

# ═══════════════════════════════════════════════════════════════
# НАСТРОЙКИ ИСТОЧНИКОВ
# ═══════════════════════════════════════════════════════════════
SITES = {
    "lenta": {
        "name": "Lenta.ru",
        "rss_url": "https://lenta.ru/rss",
        "title_tag": ("h1", "topic-body__titles"),
        "text_tags": [("p", "topic-body__content-text")],
        "cover_tag": ("img", "picture__image"),
    },
    "rt": {
        "name": "RT",
        "rss_url": "https://russian.rt.com/rss",
        "title_tag": ("h1", "article__heading"),
        "text_tags": [
            ("div", "article__text"),
            ("div", "article__text-paragraph"),
        ],
        "cover_tag": None,
    },
    "rg": {
        "name": "Российская газета",
        "rss_url": "https://rg.ru/xml/index.xml",
        "title_tag": ("h1", "article__title"),
        "text_tags": [
            ("div", "article__text"),
            ("div", "text-content"),
        ],
        "cover_tag": ("img", "article__image"),
    },
    "ria": {
        "name": "РИА Новости",
        "rss_url": "https://ria.ru/export/rss2/archive/index.xml",
        "title_tag": ("h1", "article__title"),
        "text_tags": [
            ("div", "article__text"),
            ("div", "article__body"),
        ],
        "cover_tag": ("img", "article__image"),
    },
    "iz": {
        "name": "Известия",
        "rss_url": "https://iz.ru/xml/rss/all.xml",
        "title_tag": ("h1", "article_title"),
        "text_tags": [
            ("div", "article_text"),
            ("div", "text-ib"),
        ],
        "cover_tag": None,
    },
}

PHOTO_CAPTION_PATTERNS = [
    r'^Фото:', r'^Иллюстрация:', r'^Изображение:', r'^Picture:', r'^Image:',
]

STUB_IMAGE_PATTERNS = [
    r'placeholder', r'stub', r'blank', r'default', r'logo',
    r'icon', r'favicon', r'sprite', r'1x1', r'pixel',
    r'share', r'social', r'og-image', r'no-image', r'noimage',
]

# ═══════════════════════════════════════════════════════════════
# КАТЕГОРИЗАЦИЯ ПО КЛЮЧЕВЫМ СЛОВАМ
# ═══════════════════════════════════════════════════════════════
CATEGORY_KEYWORDS = {
    'Политика': [
        'путин', 'трамп', 'зеленск', 'нато', 'кремль', 'госдум', 'мид',
        'санкц', 'парламент', 'выбор', 'президент', 'правительств', 'депутат',
        'лавров', 'песков', 'захаров', 'байден', 'макрон', 'шольц',
    ],
    'Экономика': [
        'рубл', 'доллар', 'евро', 'биржа', 'цен', 'банк', 'инфляц',
        'бюджет', 'нефт', 'газ', 'акци', 'валют', 'налог', 'кредит',
        'ипотек', 'ставк', 'цб ', 'бирж',
    ],
    'Общество': [
        'школ', 'врач', 'больниц', 'семь', 'дет', 'пенси', 'выплат',
        'социал', 'жител', 'образован', 'студент', 'учител', 'родител',
        'медицин', 'здоров', 'культур', 'театр', 'музе',
    ],
    'Происшествия': [
        'умер', 'погиб', 'авар', 'пожар', 'дтп', 'убийств', 'взрыв',
        'катастроф', 'теракт', 'задержан', 'арест', 'суд ', 'мвд',
        'уголовн', 'преступ', 'нападен', 'ограблен', 'мошенник',
    ],
    'Наука': [
        'учён', 'исследован', 'наук', 'открыт', 'космос', 'нейросет',
        'ии ', 'искусственн', 'технолог', 'спутник', 'марс', 'луна',
        'телескоп', 'эксперимент', 'изобретен',
    ],
    'Авто': [
        'авто', 'машин', 'кроссовер', 'двигател', 'бензин', 'дорог',
        'электромобил', 'бпла', 'дрон', 'водител', 'гаи', 'дпс',
        'пробк', 'трасс', 'автомобил', 'такси',
    ],
}


def guess_category(title, default_category):
    """Определяет категорию по ключевым словам в заголовке (только news)."""
    title_lower = title.lower()
    for cat_name, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in title_lower for kw in keywords):
            category, _ = Category.objects.get_or_create(
                name=cat_name,
                defaults={'section': 'news'},
            )
            return category
    return default_category


def _transliterate(text):
    """Простая транслитерация для slug."""
    mapping = {
        'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
        'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
        'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
        'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
        'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
    }
    result = []
    for char in text.lower():
        result.append(mapping.get(char, char))
    return re.sub(r'[^a-z0-9-]+', '-', ''.join(result)).strip('-')


# ═══════════════════════════════════════════════════════════════
# УТИЛИТЫ
# ═══════════════════════════════════════════════════════════════

def is_photo_caption(text):
    return any(re.match(p, text.strip(), re.IGNORECASE) for p in PHOTO_CAPTION_PATTERNS)


def is_stub_image(url):
    if not url:
        return True
    low = url.lower()
    return any(re.search(p, low) for p in STUB_IMAGE_PATTERNS)


def extract_img_src(img, base_url):
    src = img.get("data-src") or img.get("data-original") or img.get("src")
    if src and not src.startswith("data:"):
        return requests.compat.urljoin(base_url, src)

    srcset = img.get("srcset") or img.get("data-srcset")
    if srcset:
        candidates = []
        for part in srcset.split(","):
            part = part.strip()
            if not part:
                continue
            url_part = part.split()[0]
            width = 0
            for token in part.split()[1:]:
                if token.endswith("w"):
                    try:
                        width = int(token[:-1])
                    except ValueError:
                        pass
            candidates.append((width, url_part))
        if candidates:
            candidates.sort(reverse=True, key=lambda x: x[0])
            return requests.compat.urljoin(base_url, candidates[0][1])
    return ""


def find_cover_image(soup, config, link, rss_entry=None):
    cover_tag = config.get("cover_tag")
    if cover_tag:
        tag_name, class_name = cover_tag
        element = soup.find(tag_name, class_=class_name)
        if element:
            if element.name == "div":
                img = element.find("img")
                if img:
                    src = extract_img_src(img, link)
                    if src and not is_stub_image(src):
                        return src
            elif element.name == "img":
                src = extract_img_src(element, link)
                if src and not is_stub_image(src):
                    return src

    for tag_name, class_name in config.get("text_tags", []):
        container = soup.find(tag_name, class_=class_name)
        if not container:
            continue
        for img in container.find_all("img"):
            src = extract_img_src(img, link)
            if src and not is_stub_image(src):
                return src

    for selector in [
        {"name": "div", "attrs": {"role": "article"}},
        {"name": "div", "attrs": {"itemprop": "articleBody"}},
        {"name": "article", "attrs": {}},
    ]:
        container = soup.find(**selector)
        if container:
            for img in container.find_all("img"):
                src = extract_img_src(img, link)
                if src and not is_stub_image(src):
                    return src

    img = soup.find("img", attrs={"itemprop": "image"})
    if img:
        src = extract_img_src(img, link)
        if src and not is_stub_image(src):
            return src

    for cls in ("article__image", "article-image", "picture__image", "article_image"):
        img = soup.find("img", class_=cls)
        if img:
            src = extract_img_src(img, link)
            if src and not is_stub_image(src):
                return src

    article = soup.find("article")
    if article:
        for img in article.find_all("img"):
            src = extract_img_src(img, link)
            if src and not is_stub_image(src):
                return src

    og_img = soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        url = og_img["content"]
        if not is_stub_image(url):
            return url

    if rss_entry:
        media = rss_entry.get("media_content")
        if media and isinstance(media, list) and media[0].get("url"):
            url = media[0]["url"]
            if not is_stub_image(url):
                return url
        thumb = rss_entry.get("media_thumbnail")
        if thumb and isinstance(thumb, list) and thumb[0].get("url"):
            url = thumb[0]["url"]
            if not is_stub_image(url):
                return url
        enclosures = rss_entry.get("enclosures")
        if enclosures and isinstance(enclosures, list):
            for enc in enclosures:
                if enc.get("type", "").startswith("image/") and enc.get("href"):
                    url = enc["href"]
                    if not is_stub_image(url):
                        return url

    return ""


def get_news_links_rss(site_key):
    config = SITES[site_key]
    try:
        r = requests.get(config["rss_url"], headers=HEADERS, timeout=10)
        r.raise_for_status()
        feed = feedparser.parse(r.content)
    except Exception as e:
        print(f"  ❌ Не удалось загрузить RSS ({config['name']}): {e}")
        return []

    articles = []
    for entry in feed.entries[:5]:
        articles.append({
            "title": entry.get("title", "Без заголовка"),
            "link": entry.get("link", ""),
            "rss_description": entry.get("description", ""),
            "rss_entry": entry,
        })
    return articles


def extract_text(soup, config, rss_desc):
    text_parts = []

    for tag_name, class_name in config.get("text_tags", []):
        elements = soup.find_all(tag_name, class_=class_name)
        if not elements:
            continue
        for el in elements:
            if el.name in ("div", "section", "article"):
                inner_ps = el.find_all("p")
                if inner_ps:
                    for p in inner_ps:
                        txt = p.get_text(separator=" ", strip=True)
                        if txt and not is_photo_caption(txt) and len(txt) > 15:
                            text_parts.append(txt)
                else:
                    txt = el.get_text(separator=" ", strip=True)
                    if txt and not is_photo_caption(txt) and len(txt) > 40:
                        text_parts.append(txt)
            else:
                txt = el.get_text(separator=" ", strip=True)
                if txt and not is_photo_caption(txt) and len(txt) > 15:
                    text_parts.append(txt)
        if text_parts:
            break

    if not text_parts:
        for selector in [
            {"name": "div", "attrs": {"role": "article"}},
            {"name": "div", "attrs": {"itemprop": "articleBody"}},
            {"name": "article", "attrs": {}},
        ]:
            container = soup.find(**selector)
            if not container:
                continue
            inner_ps = container.find_all("p")
            if inner_ps:
                for p in inner_ps:
                    txt = p.get_text(separator=" ", strip=True)
                    if txt and not is_photo_caption(txt) and len(txt) > 15:
                        text_parts.append(txt)
            if not text_parts:
                txt = container.get_text(separator=" ", strip=True)
                if txt and len(txt) > 100:
                    text_parts.append(txt)
            if text_parts:
                break

    if not text_parts:
        best_div = None
        best_len = 0
        for div in soup.find_all("div"):
            if len(div.find_all("a")) > 10 or len(div.find_all("script")) > 2:
                continue
            txt = div.get_text(separator=" ", strip=True)
            if len(txt) > best_len and len(txt) < 20000:
                best_len = len(txt)
                best_div = div
        if best_div:
            inner_ps = best_div.find_all("p")
            if inner_ps:
                for p in inner_ps:
                    txt = p.get_text(separator=" ", strip=True)
                    if txt and not is_photo_caption(txt) and len(txt) > 15:
                        text_parts.append(txt)
            if not text_parts:
                txt = best_div.get_text(separator=" ", strip=True)
                if txt and len(txt) > 100:
                    text_parts.append(txt)

    seen = set()
    unique = []
    for t in text_parts:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return "\n\n".join(unique)


def parse_full_article(article_data, site_key):
    config = SITES[site_key]
    title = article_data['title']
    link = article_data['link']
    rss_desc = article_data['rss_description']
    rss_entry = article_data.get('rss_entry')

    text_md = ""
    cover_url = ""

    try:
        response = requests.get(link, headers=HEADERS, timeout=10)
        response.raise_for_status()
        response.encoding = "utf-8"
        soup = BeautifulSoup(response.text, "html.parser")

        full_text = extract_text(soup, config, rss_desc)
        full_text = re.sub(r'[ \t]+', ' ', full_text)

        if full_text and len(full_text) > 50:
            text_md = text_to_markdown(full_text)
        else:
            clean_rss = re.sub(r'<[^>]+>', '', rss_desc)
            text_md = text_to_markdown(clean_rss.strip())

        cover_url = find_cover_image(soup, config, link, rss_entry)

        print(f"  📄 Текст: {len(full_text)} симв., обложка: {'есть' if cover_url else 'нет'}")

    except Exception as e:
        print(f"  ⚠️ HTML недоступен ({e}). Используем RSS.")
        clean_rss = re.sub(r'<[^>]+>', '', rss_desc)
        text_md = text_to_markdown(clean_rss.strip())

    return {"title": title, "text_md": text_md, "cover_url": cover_url, "source_url": link}


def get_or_create_default_category():
    category, _ = Category.objects.get_or_create(
        name="Новости",
        defaults={'section': 'news'},
    )
    return category


def get_or_create_default_tags(site_name):
    tag_names = ["новости", site_name, "Россия", "мир"]
    tags = []
    for name in tag_names:
        tag, _ = Tag.objects.get_or_create(name=name)
        tags.append(tag)
    return tags


def import_news_to_django(site_key="lenta", author_username="sulik"):
    if site_key not in SITES:
        print(f"❌ Сайт '{site_key}' не поддерживается. Доступны: {list(SITES.keys())}")
        return

    config = SITES[site_key]
    User = get_user_model()

    try:
        author = User.objects.get(username=author_username)
    except User.DoesNotExist:
        print(f"❌ Пользователь {author_username} не найден!")
        return

    default_category = get_or_create_default_category()
    default_tags = get_or_create_default_tags(config["name"])

    print(f"🌐 Источник: {config['name']}")
    print(f"📂 Категория по умолчанию: {default_category.name}")
    print(f"🏷️  Теги: {', '.join(t.name for t in default_tags)}\n")

    articles_data = get_news_links_rss(site_key)
    print(f"Найдено новостей в ленте: {len(articles_data)}\n")

    if not articles_data:
        print("❌ Новостей нет. Возможно, RSS недоступен с этого сервера.")
        return

    created_count = 0
    skipped_no_cover = 0

    for i, data in enumerate(articles_data, 1):
        print(f"[{i}/{len(articles_data)}] {data['title']}")

        article = parse_full_article(data, site_key)

        if Post.objects.filter(title=article['title']).exists():
            print("  ⏩ Уже есть в базе.")
            continue

        if not article['cover_url']:
            print("  ⚠️ Обложка не найдена — пропускаем.")
            skipped_no_cover += 1
            continue

        # 🎯 Автоопределение рубрики по заголовку
        category = guess_category(article['title'], default_category)
        print(f"  📂 Рубрика: {category.name}")

        excerpt_text = re.sub(r'[#*>`_\[\]]', '', article['text_md'])[:200].strip()

        post = Post(
            title=article['title'],
            content=article['text_md'],
            excerpt=excerpt_text + "..." if excerpt_text else "",
            author=author,
            status='draft',
            category=category,
        )

        try:
            img_response = requests.get(article['cover_url'], headers=HEADERS, timeout=10)
            img_response.raise_for_status()
            ext = article['cover_url'].split('.')[-1].split('?')[0]
            if ext.lower() not in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
                ext = 'jpg'
            filename = f"{uuid.uuid4().hex}.{ext}"
            post.cover.save(filename, ContentFile(img_response.content), save=False)
            print("  🖼️  Обложка скачана.")
        except Exception as e:
            print(f"  ⚠️  Ошибка скачивания обложки: {e}")
            continue

        try:
            post.save()
            post.tags.set(default_tags)
            created_count += 1
            print("  ✅ Сохранено (черновик).")
        except Exception as e:
            print(f"  ❌ Ошибка БД: {e}")

        time.sleep(2)

    print(f"\n🎉 Импорт завершён! Создано: {created_count}, пропущено (без обложки): {skipped_no_cover}")
