from io import BytesIO
import re
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ContactMessage, Project, ProjectImage, SiteSetting


class SiteSettingsTests(TestCase):
    def test_settings_are_shown_on_site(self):
        SiteSetting.objects.filter(key="author_name").update(value="Новый автор")
        SiteSetting.objects.filter(key="hero_text").update(value="Новый рассказ о себе")
        home = self.client.get(reverse("portfolio:home"))
        self.assertContains(home, "Новый автор")
        self.assertContains(home, "Новый рассказ о себе")
        for name in ("projects", "contacts", "blog"):
            self.assertContains(self.client.get(reverse(f"portfolio:{name}")), "Новый автор")

    def test_admin_can_edit_and_add_settings(self):
        user = get_user_model().objects.create_superuser("settings-admin", password="test-password")
        self.client.force_login(user)
        setting = SiteSetting.objects.get(key="author_name")
        response = self.client.post(
            reverse("admin:portfolio_sitesetting_change", args=[setting.pk]),
            {"key": "author_name", "value": "Автор из админки"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(reverse("portfolio:home")), "Автор из админки")
        response = self.client.post(
            reverse("admin:portfolio_sitesetting_add"),
            {"key": "new_setting", "value": "Новое значение"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(SiteSetting.objects.filter(key="new_setting").exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            SiteSetting.objects.create(key="author_name", value="Дубликат")

    def test_default_values_without_saved_settings(self):
        SiteSetting.objects.all().delete()
        response = self.client.get(reverse("portfolio:home"))
        self.assertContains(response, "Иван Черепанов")
        self.assertContains(response, "Учусь создавать веб-приложения")
        self.assertFalse(SiteSetting.objects.exists())


class ProjectTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)
        Project.objects.all().delete()
        self.project = Project.objects.create(
            title="Мой проект",
            slug="my-project",
            description="Краткое описание",
            details="Подробности проекта",
            technology="Django",
        )
        output = BytesIO()
        Image.new("RGB", (120, 100), "red").save(output, format="PNG")
        self.project.cover.save("city.png", SimpleUploadedFile("city.png", output.getvalue()))

    def test_project_is_shown_on_both_lists_and_detail(self):
        url = reverse("portfolio:project_detail", args=[self.project.slug])
        for name in ("home", "projects"):
            response = self.client.get(reverse(f"portfolio:{name}"))
            self.assertContains(response, self.project.title)
            self.assertContains(response, url)
        response = self.client.get(url)
        self.assertContains(response, self.project.details)
        self.assertContains(response, "/media/project_covers/")
        self.assertContains(response, 'aria-current="location"')

    def test_editing_project_updates_all_pages(self):
        self.project.title = "Новое название"
        self.project.save()
        for url in (
            reverse("portfolio:home"),
            reverse("portfolio:projects"),
            reverse("portfolio:project_detail", args=[self.project.slug]),
        ):
            self.assertContains(self.client.get(url), "Новое название")

    def test_rich_text_is_sanitized_on_detail_page(self):
        self.project.details = (
            '<p>Текст <strong>важный</strong> '
            '<a href="https://example.com">ссылка</a></p>'
            '<script>alert("xss")</script><img src=x onerror="alert(1)">'
            '<a href="javascript:alert(1)">опасная ссылка</a>'
        )
        self.project.save()
        response = self.client.get(reverse("portfolio:project_detail", args=[self.project.slug]))
        self.assertContains(response, "<strong>важный</strong>", html=True)
        self.assertContains(response, 'href="https://example.com"')
        self.assertNotContains(response, "<script")
        self.assertNotContains(response, 'onerror="alert(1)"')
        self.assertNotContains(response, 'href="javascript:')

    def test_admin_uses_ckeditor_for_project_details(self):
        user = get_user_model().objects.create_superuser("rich-editor", password="test-password")
        self.client.force_login(user)
        response = self.client.get(reverse("admin:portfolio_project_change", args=[self.project.pk]))
        self.assertContains(response, "django_ckeditor_5/dist/bundle.js")
        self.assertContains(response, "django_ckeditor_5")
        self.assertContains(response, "image_cropping/js/dist/image_cropping.min.js")
        self.assertContains(response, 'data-field-name="cover"')
        self.assertContains(response, 'data-image-field="cover"')
        self.assertContains(response, "Сохранить и продолжить редактирование")

    def test_cover_crop_generates_same_size_thumbnail(self):
        self.project.cover_crop = "10,20,110,70"
        self.project.save()
        response = self.client.get(reverse("portfolio:project_detail", args=[self.project.slug]))
        src = re.search(r'<img src="([^"]+)" alt="" width="560" height="280">', response.content.decode())
        self.assertIsNotNone(src)
        self.assertNotEqual(src.group(1), self.project.cover.url)
        relative_name = unquote(src.group(1).removeprefix("/media/"))
        with self.project.cover.storage.open(relative_name, "rb") as file:
            with Image.open(file) as thumbnail:
                self.assertEqual(thumbnail.size, (1120, 560))

    def test_empty_list_missing_project_and_cover(self):
        self.project.cover = ""
        self.project.save()
        self.assertContains(self.client.get(reverse("portfolio:home")), "<span>✦</span>")
        self.assertContains(
            self.client.get(reverse("portfolio:project_detail", args=[self.project.slug])),
            "<span>✦</span>",
        )
        self.assertEqual(
            self.client.get(reverse("portfolio:project_detail", args=["unknown"])).status_code,
            404,
        )
        self.project.delete()
        for name in ("home", "projects"):
            self.assertContains(self.client.get(reverse(f"portfolio:{name}")), "Здесь скоро появятся проекты.")

    def test_admin_can_create_project(self):
        user = get_user_model().objects.create_superuser("admin", password="test-password")
        self.client.force_login(user)
        response = self.client.post(
            reverse("admin:portfolio_project_add"),
            {
                "title": "Новый проект",
                "slug": "new-project",
                "description": "Описание",
                "details": "Подробности",
                "technology": "Python",
                "cover": "",
                "images-TOTAL_FORMS": "1",
                "images-INITIAL_FORMS": "0",
                "images-MIN_NUM_FORMS": "0",
                "images-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Project.objects.filter(slug="new-project").exists())
        self.assertContains(self.client.get(reverse("portfolio:home")), "Новый проект")

    def test_admin_inline_upload_and_gallery(self):
        user = get_user_model().objects.create_superuser("editor", password="test-password")
        self.client.force_login(user)
        output = BytesIO()
        Image.new("RGB", (2, 2), "red").save(output, format="PNG")
        upload = SimpleUploadedFile("image.png", output.getvalue(), content_type="image/png")
        response = self.client.post(
            reverse("admin:portfolio_project_change", args=[self.project.pk]),
            {
                "title": self.project.title,
                "slug": self.project.slug,
                "description": self.project.description,
                "details": self.project.details,
                "technology": self.project.technology,
                "images-TOTAL_FORMS": "1",
                "images-INITIAL_FORMS": "0",
                "images-MIN_NUM_FORMS": "0",
                "images-MAX_NUM_FORMS": "1000",
                "images-0-image": upload,
                "images-0-caption": "Пример изображения",
            },
        )
        self.assertEqual(response.status_code, 302)
        image = ProjectImage.objects.get(project=self.project)
        self.assertTrue(image.image.storage.exists(image.image.name))
        page = self.client.get(reverse("portfolio:project_detail", args=[self.project.slug]))
        self.assertContains(page, image.image.url)
        self.assertContains(page, 'alt="Пример изображения"')

    def test_admin_uploads_cover(self):
        user = get_user_model().objects.create_superuser("cover-editor", password="test-password")
        self.client.force_login(user)
        output = BytesIO()
        Image.new("RGB", (2, 2), "blue").save(output, format="PNG")
        upload = SimpleUploadedFile("cover.png", output.getvalue(), content_type="image/png")
        response = self.client.post(
            reverse("admin:portfolio_project_change", args=[self.project.pk]),
            {
                "title": self.project.title,
                "slug": self.project.slug,
                "description": self.project.description,
                "details": self.project.details,
                "technology": self.project.technology,
                "cover": upload,
                "images-TOTAL_FORMS": "0",
                "images-INITIAL_FORMS": "0",
                "images-MIN_NUM_FORMS": "0",
                "images-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertTrue(self.project.cover.storage.exists(self.project.cover.name))
        for url in (
            reverse("portfolio:home"),
            reverse("portfolio:projects"),
            reverse("portfolio:project_detail", args=[self.project.slug]),
        ):
            self.assertContains(self.client.get(url), "/media/project_covers/")

    def test_contact_form_still_saves_messages(self):
        response = self.client.post(
            reverse("portfolio:contacts"),
            {"name": "Иван", "email": "ivan@example.com", "message": "Привет!"},
        )
        self.assertRedirects(response, reverse("portfolio:contacts"))
        self.assertTrue(ContactMessage.objects.filter(email="ivan@example.com").exists())
