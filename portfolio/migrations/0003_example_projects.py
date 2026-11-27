from django.db import migrations


def create_example_projects(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    projects = [
        {
            "slug": "city-guide",
            "title": "Гид по городу",
            "description": "Подборка любимых мест для прогулок и встреч с друзьями.",
            "technology": "HTML и CSS",
            "cover": "portfolio/city.svg",
            "details": (
                "В гиде есть три подборки: прогулки, кофейни и места для встреч. "
                "Я собрала для каждой категории несколько карточек с адресами и короткими "
                "заметками. На этом проекте я училась раскладывать карточки в сетку "
                "и проверять, удобно ли читать их на телефоне."
            ),
        },
        {
            "slug": "habit-tracker",
            "title": "Трекер привычек",
            "description": "Небольшое приложение, которое помогает отмечать ежедневные цели.",
            "technology": "Python",
            "cover": "portfolio/habits.svg",
            "details": (
                "В трекере можно добавить привычку, отметить выполнение за сегодня "
                "и посмотреть, сколько дней за неделю удалось её соблюдать. "
                "При разработке я потренировалась работать с датами и хранить отметки по дням."
            ),
        },
    ]
    for project in projects:
        slug = project.pop("slug")
        Project.objects.using(schema_editor.connection.alias).get_or_create(
            slug=slug, defaults=project
        )


class Migration(migrations.Migration):
    dependencies = [("portfolio", "0002_project")]

    operations = [migrations.RunPython(create_example_projects, migrations.RunPython.noop)]
