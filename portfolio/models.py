from django.db import models


class SiteSetting(models.Model):
    key = models.SlugField("Ключ", unique=True, max_length=100)
    value = models.TextField("Значение")

    class Meta:
        ordering = ["key"]
        verbose_name = "настройка сайта"
        verbose_name_plural = "настройки сайта"

    def __str__(self):
        return self.key


class Project(models.Model):
    title = models.CharField("Название", max_length=200)
    slug = models.SlugField("Адрес", unique=True, help_text="Латинские буквы, цифры, дефисы и подчёркивания.")
    description = models.TextField("Краткое описание")
    details = models.TextField("О проекте")
    technology = models.CharField("Технологии", max_length=200)
    cover = models.ImageField(
        "Обложка",
        upload_to="project_covers/",
        blank=True,
        help_text="Загрузите изображение для карточки проекта. Поле необязательно.",
    )

    class Meta:
        ordering = ["id"]
        verbose_name = "проект"
        verbose_name_plural = "проекты"

    def __str__(self):
        return self.title


class ProjectImage(models.Model):
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="images", verbose_name="Проект"
    )
    image = models.ImageField("Изображение", upload_to="projects/")
    caption = models.CharField("Подпись", max_length=200, blank=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "изображение"
        verbose_name_plural = "изображения"

    def __str__(self):
        return self.caption or f"Изображение проекта «{self.project}»"


class ContactMessage(models.Model):
    name = models.CharField("Имя", max_length=100)
    email = models.EmailField("Электронная почта")
    message = models.TextField("Сообщение", max_length=2000)
    created_at = models.DateTimeField("Дата отправки", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "сообщение"
        verbose_name_plural = "сообщения"

    def __str__(self):
        return self.name
