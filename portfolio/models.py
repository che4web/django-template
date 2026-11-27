from django.conf import settings
from django.db import models
from django.utils import timezone
from django_ckeditor_5.fields import CKEditor5Field
from image_cropping import ImageRatioField


class SiteSetting(models.Model):
    key = models.SlugField("Ключ", unique=True, max_length=100)
    value = models.TextField("Значение")

    class Meta:
        ordering = ["key"]
        verbose_name = "настройка сайта"
        verbose_name_plural = "настройки сайта"

    def __str__(self):
        return self.key


class Post(models.Model):
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
        verbose_name="Автор",
    )
    title = models.CharField("Заголовок", max_length=200)
    slug = models.SlugField(
        "Адрес", unique=True, help_text="Латинские буквы, цифры, дефисы и подчёркивания."
    )
    body = CKEditor5Field("Текст")
    published_at = models.DateTimeField("Дата публикации", default=timezone.now)
    is_published = models.BooleanField("Опубликовано", default=False)

    class Meta:
        ordering = ["-published_at", "-id"]
        verbose_name = "запись блога"
        verbose_name_plural = "записи блога"

    def __str__(self):
        return self.title


class Comment(models.Model):
    class Status(models.TextChoices):
        PUBLISHED = "published", "Опубликован"
        PENDING = "pending", "На модерации"

    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="comments", verbose_name="Статья"
    )
    name = models.CharField("Имя", max_length=100)
    text = models.TextField("Комментарий", max_length=2000)
    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("Дата", auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "комментарий"
        verbose_name_plural = "комментарии"

    def __str__(self):
        return f"{self.name} — {self.post}"


class Project(models.Model):
    title = models.CharField("Название", max_length=200)
    slug = models.SlugField("Адрес", unique=True, help_text="Латинские буквы, цифры, дефисы и подчёркивания.")
    description = models.TextField("Краткое описание")
    details = CKEditor5Field("О проекте")
    technology = models.CharField("Технологии", max_length=200)
    cover = models.ImageField(
        "Обложка",
        upload_to="project_covers/",
        blank=True,
        help_text=(
            "Загрузите обложку и нажмите «Сохранить и продолжить редактирование». "
            "После сохранения ниже появится выбор области кадрирования."
        ),
    )
    cover_crop = ImageRatioField(
        "cover",
        "1120x560",
        verbose_name="Кадрирование обложки",
        help_text="Выделите область изображения и сохраните проект.",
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
