from .models import Category, Tag


def categories_menu(request):
    """Добавляет в контекст новости, обзоры и теги."""
    return {
        'news_categories': Category.objects.filter(section='news').order_by('name'),
        'review_categories': Category.objects.filter(section='review').order_by('name'),
        'tags_menu': Tag.objects.all().order_by('name')[:15],
    }
