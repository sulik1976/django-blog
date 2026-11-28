from django.db import migrations

# name у Category уникален, а importer уже создаёт новостную категорию «Авто»,
# поэтому авто-обзоры получают отдельное имя.
REVIEW_CATEGORIES = [
    ('Авто (обзоры)', 'avto-obzory'),
    ('Бытовая техника', 'bytovaya-tekhnika'),
]


def seed(apps, schema_editor):
    Category = apps.get_model('main', 'Category')
    for name, slug in REVIEW_CATEGORIES:
        Category.objects.get_or_create(
            slug=slug, defaults={'name': name, 'section': 'review'},
        )


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0002_alter_category_options_category_section'),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
