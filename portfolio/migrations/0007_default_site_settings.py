from django.db import migrations


def create_default_settings(apps, schema_editor):
    SiteSettings = apps.get_model("portfolio", "SiteSettings")
    SiteSettings.objects.using(schema_editor.connection.alias).get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [("portfolio", "0006_sitesettings")]

    operations = [migrations.RunPython(create_default_settings, migrations.RunPython.noop)]
