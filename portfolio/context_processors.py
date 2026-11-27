from django.conf import settings

from .models import SiteSetting


def site_settings(request):
    defaults = {
        "author_name": "Иван Черепанов",
        "hero_text": "Учусь создавать веб-приложения на Python и Django. Здесь я собираю свои первые проекты.",
    }
    defaults.update(SiteSetting.objects.values_list("key", "value"))
    return {"site_settings": defaults, "vite_dev": settings.DEBUG and settings.VITE_DEV}
