from django.db import migrations, models


def transfer_settings(apps, schema_editor):
    alias = schema_editor.connection.alias
    old = apps.get_model("portfolio", "SiteSettings").objects.using(alias).filter(pk=1).first()
    if old:
        Setting = apps.get_model("portfolio", "SiteSetting")
        for key in ("author_name", "hero_text"):
            Setting.objects.using(alias).update_or_create(key=key, defaults={"value": getattr(old, key)})


def restore_settings(apps, schema_editor):
    alias = schema_editor.connection.alias
    Setting = apps.get_model("portfolio", "SiteSetting")
    values = dict(Setting.objects.using(alias).filter(key__in=["author_name", "hero_text"]).values_list("key", "value"))
    OldSettings = apps.get_model("portfolio", "SiteSettings")
    OldSettings.objects.using(alias).update_or_create(pk=1, defaults=values)


class Migration(migrations.Migration):
    dependencies = [("portfolio", "0007_default_site_settings")]

    operations = [
        migrations.CreateModel(
            name="SiteSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.SlugField(max_length=100, unique=True, verbose_name="Ключ")),
                ("value", models.TextField(verbose_name="Значение")),
            ],
            options={
                "verbose_name": "настройка сайта",
                "verbose_name_plural": "настройки сайта",
                "ordering": ["key"],
            },
        ),
        migrations.RunPython(transfer_settings, restore_settings),
        migrations.DeleteModel(name="SiteSettings"),
    ]
