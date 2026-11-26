from datetime import datetime, timezone

from django.db import migrations


def create_example_posts(apps, schema_editor):
    Post = apps.get_model("portfolio", "Post")
    posts = [
        {
            "slug": "first-portfolio",
            "title": "Как я собрала своё первое портфолио",
            "published_at": datetime(2026, 11, 20, tzinfo=timezone.utc),
            "body": (
                "<p>Начала с двух проектов и короткого рассказа о себе. "
                "Когда у сайта появились отдельные страницы, я вынесла шапку и подвал "
                "в общий шаблон. Теперь ссылки в меню можно поменять в одном файле.</p>"
            ),
        },
        {
            "slug": "contact-form",
            "title": "Что происходит после нажатия «Отправить»",
            "published_at": datetime(2026, 11, 13, tzinfo=timezone.utc),
            "body": (
                "<p>Пока я делала форму обратной связи, разобралась, зачем Django проверяет "
                "данные на сервере. Теперь форма подсказывает, какое поле нужно исправить, "
                "а после успешной отправки сообщение появляется в админке.</p>"
            ),
        },
    ]
    for post in posts:
        slug = post.pop("slug")
        Post.objects.using(schema_editor.connection.alias).get_or_create(
            slug=slug, defaults={**post, "is_published": True}
        )


class Migration(migrations.Migration):
    dependencies = [("portfolio", "0012_post")]

    operations = [migrations.RunPython(create_example_posts, migrations.RunPython.noop)]
