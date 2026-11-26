from io import BytesIO
import re
from datetime import timedelta
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Comment, ContactMessage, Post, Project, ProjectImage, SiteSetting
from .services import create_comment


class CommentServiceTests(TestCase):
    def setUp(self):
        self.post = Post.objects.create(title="Запись", slug="service-post", body="Текст")

    def test_clean_comment_is_published_and_trimmed(self):
        comment = create_comment(post=self.post, name="  Анна  ", text="  Спасибо!  ")
        self.assertEqual(comment.status, Comment.Status.PUBLISHED)
        self.assertEqual((comment.name, comment.text), ("Анна", "Спасибо!"))

    def test_links_and_phrases_go_to_moderation(self):
        examples = [
            "Ссылки: https://example.com и www.example.org",
            "Предлагаю КУПИТЬ ПОДПИСЧИКОВ",
            "Вас ждёт бесплатный выигрыш",
        ]
        for text in examples:
            with self.subTest(text=text):
                comment = create_comment(post=self.post, name="Гость", text=text)
                self.assertEqual(comment.status, Comment.Status.PENDING)
        allowed = create_comment(post=self.post, name="Гость", text="https://example.com")
        self.assertEqual(allowed.status, Comment.Status.PUBLISHED)

    def test_duplicate_is_limited_to_recent_comments_on_same_post(self):
        original = create_comment(post=self.post, name="А", text="Повтор")
        duplicate = create_comment(post=self.post, name="Б", text=" Повтор ")
        self.assertEqual(duplicate.status, Comment.Status.PENDING)
        other = Post.objects.create(title="Другая", slug="service-other", body="Текст")
        self.assertEqual(
            create_comment(post=other, name="А", text="Повтор").status, Comment.Status.PUBLISHED
        )
        Comment.objects.filter(pk__in=[original.pk, duplicate.pk]).update(
            created_at=timezone.now() - timedelta(hours=25)
        )
        self.assertEqual(
            create_comment(post=self.post, name="А", text="Повтор").status, Comment.Status.PUBLISHED
        )


class AuthorAccountTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.author = User.objects.create_user("author", password="test-password")
        self.other = User.objects.create_user("other", password="test-password")
        self.own = Post.objects.create(
            author=self.author, title="Мой черновик", slug="own-draft", body="<p>Черновик</p>"
        )
        self.foreign = Post.objects.create(
            author=self.other, title="Чужая статья", slug="other-post", body="<p>Текст</p>"
        )

    def test_login_redirects_and_safe_next(self):
        url = reverse("portfolio:account")
        self.assertRedirects(
            self.client.get(url), f'{reverse("portfolio:login")}?next={url}',
            fetch_redirect_response=False,
        )
        response = self.client.post(
            reverse("portfolio:login"),
            {"username": "author", "password": "test-password", "next": "https://evil.example/"},
        )
        self.assertRedirects(response, url)
        self.assertNotContains(self.client.get(url), self.foreign.title)
        self.assertContains(self.client.get(url), self.own.title)

    def test_anonymous_cannot_edit_or_preview(self):
        for name in ("post_edit", "post_preview"):
            response = self.client.get(reverse(f"portfolio:{name}", args=[self.own.pk]))
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith(reverse("portfolio:login")))

    def test_author_can_create_and_cannot_change_ownership(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse("portfolio:post_create"), {
            "title": "Новая статья", "slug": "new-article", "body": "<p>Текст</p>",
            "published_at": "2026-01-01T12:00", "author": self.other.pk,
        })
        self.assertRedirects(response, reverse("portfolio:account"))
        created = Post.objects.get(slug="new-article")
        self.assertEqual(created.author, self.author)
        self.assertFalse(created.is_published)
        self.assertEqual(self.client.get(reverse("portfolio:post_detail", args=[created.slug])).status_code, 404)
        self.assertContains(self.client.get(reverse("portfolio:post_preview", args=[created.pk])), "Новая статья")
        self.assertContains(self.client.get(reverse("portfolio:post_create")), "django_ckeditor_5/dist/bundle.js")

    def test_author_can_edit_own_and_publish(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse("portfolio:post_edit", args=[self.own.pk]), {
            "title": "Опубликованная статья", "slug": "own-draft", "body": "<p>Готово</p>",
            "published_at": "2026-01-01T12:00", "is_published": "on", "author": self.other.pk,
        })
        self.assertRedirects(response, reverse("portfolio:account"))
        self.own.refresh_from_db()
        self.assertEqual(self.own.author, self.author)
        self.assertTrue(self.own.is_published)
        self.assertContains(self.client.get(reverse("portfolio:post_detail", args=[self.own.slug])), "Готово")

    def test_cannot_access_or_modify_another_authors_post(self):
        self.client.force_login(self.author)
        for name in ("post_edit", "post_preview"):
            url = reverse(f"portfolio:{name}", args=[self.foreign.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {"title": "Взлом"}).status_code, 404)
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.title, "Чужая статья")

    def test_invalid_form_and_csrf_logout(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        url = reverse("portfolio:post_create")
        self.assertEqual(client.post(url, {}).status_code, 403)
        client.get(url)
        response = client.post(url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        logout = reverse("portfolio:logout")
        self.assertEqual(client.get(logout).status_code, 405)
        self.assertEqual(client.post(logout, {}).status_code, 403)
        response = client.post(logout, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value})
        self.assertRedirects(response, reverse("portfolio:home"))
        self.assertEqual(client.get(reverse("portfolio:account")).status_code, 302)


class BlogTests(TestCase):
    def setUp(self):
        Post.objects.all().delete()
        self.now = timezone.now()
        self.posts = [
            Post.objects.create(
                title=f"Запись {index}",
                slug=f"post-{index}",
                body=f"<p>Текст записи {index}</p>",
                published_at=self.now - timedelta(days=index),
                is_published=True,
            )
            for index in range(5)
        ]
        self.draft = Post.objects.create(
            title="Черновик", slug="draft", body="<p>Секрет</p>", is_published=False
        )
        self.future = Post.objects.create(
            title="Будущая запись", slug="future", body="<p>Позже</p>",
            published_at=self.now + timedelta(days=1), is_published=True,
        )

    def test_blog_paginates_only_published_posts(self):
        url = reverse("portfolio:blog")
        response = self.client.get(url)
        self.assertEqual(list(response.context["page_obj"]), self.posts[:3])
        self.assertContains(response, "?page=2")
        self.assertNotContains(response, "Черновик")
        self.assertNotContains(response, "Будущая запись")
        response = self.client.get(url, {"page": 2})
        self.assertEqual(list(response.context["page_obj"]), self.posts[3:])
        self.assertContains(response, "?page=1")
        self.assertEqual(self.client.get(url, {"page": "bad"}).context["page_obj"].number, 1)
        self.assertEqual(self.client.get(url, {"page": 999}).context["page_obj"].number, 2)

    def test_details_and_inaccessible_posts(self):
        self.posts[0].body = '<p>Привет, <strong>мир</strong></p><script>alert(1)</script>'
        self.posts[0].save()
        response = self.client.get(reverse("portfolio:post_detail", args=[self.posts[0].slug]))
        self.assertContains(response, "<strong>мир</strong>", html=True)
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, 'aria-current="location"')
        for slug in ("draft", "future", "missing"):
            self.assertEqual(self.client.get(reverse("portfolio:post_detail", args=[slug])).status_code, 404)

    @override_settings(VITE_DEV=True, DEBUG=True)
    def test_vite_scripts_only_on_public_blog(self):
        for url in (
            reverse("portfolio:blog"),
            reverse("portfolio:post_detail", args=[self.posts[0].slug]),
        ):
            response = self.client.get(url)
            self.assertContains(response, 'src="/@vite/client"')
            self.assertContains(response, 'src="/blog.js"')
            self.assertNotContains(response, 'src="/static/portfolio/blog.js"')
        self.assertNotContains(self.client.get(reverse("portfolio:home")), 'src="/@vite/client"')

    @override_settings(VITE_DEV=True, DEBUG=False)
    def test_vite_is_disabled_without_debug(self):
        response = self.client.get(reverse("portfolio:blog"))
        self.assertNotContains(response, 'src="/@vite/client"')
        self.assertContains(response, 'src="/static/portfolio/blog.js"')

    def test_empty_blog(self):
        Post.objects.all().delete()
        response = self.client.get(reverse("portfolio:blog"))
        self.assertContains(response, "Здесь скоро появятся записи.")
        self.assertNotContains(response, 'aria-label="Страницы блога"')

    def test_search_and_year_filters_keep_pagination(self):
        url = reverse("portfolio:blog")
        year = str(self.now.year)
        Post.objects.filter(pk__in=[post.pk for post in self.posts]).update(
            body="<p>Python example</p>", published_at=self.now
        )
        response = self.client.get(url, {"q": "Python", "year": year})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.count, 5)
        self.assertContains(response, f"q=Python&amp;year={year}&amp;page=2")
        self.assertNotContains(response, "Черновик")
        response = self.client.get(url, {"q": "запись 3"})
        self.assertContains(response, "Запись 3")
        self.assertNotContains(response, "Запись 2")
        response = self.client.get(url, {"q": "ничего не найдено"})
        self.assertContains(response, "По заданным условиям записей не найдено.")
        response = self.client.get(url, {"year": "не год"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["year"], "")
        response = self.client.get(url, {"year": "9" * 5000})
        self.assertEqual(response.status_code, 200)

    def test_year_filter_excludes_other_years_and_unpublished(self):
        self.posts[0].published_at = self.now.replace(year=self.now.year - 2)
        self.posts[0].save()
        year = str(self.now.year - 2)
        response = self.client.get(reverse("portfolio:blog"), {"year": year})
        self.assertEqual(list(response.context["page_obj"]), [self.posts[0]])
        self.assertContains(response, f'value="{year}" selected')

    def test_admin_can_create_published_post(self):
        self.client.force_login(
            get_user_model().objects.create_superuser("blog-admin", password="test-password")
        )
        response = self.client.post(
            reverse("admin:portfolio_post_add"),
            {
                "title": "Новая заметка",
                "slug": "new-post",
                "body": "<p>Содержание</p>",
                "published_at_0": "2026-01-01",
                "published_at_1": "12:00:00",
                "is_published": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Post.objects.filter(slug="new-post").exists())
        self.assertContains(
            self.client.get(reverse("portfolio:post_detail", args=["new-post"])), "Содержание"
        )

    def test_comment_submission_and_escaping(self):
        client = Client(enforce_csrf_checks=True)
        url = reverse("portfolio:post_detail", args=[self.posts[0].slug])
        data = {"name": "Читатель", "text": '<script>alert("xss")</script>\nСпасибо!'}
        self.assertEqual(client.post(url, data).status_code, 403)
        client.get(url)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        response = client.post(url, data)
        self.assertRedirects(response, url + "#comments", fetch_redirect_response=False)
        self.assertEqual(Comment.objects.filter(post=self.posts[0]).count(), 1)
        page = client.get(url)
        self.assertContains(page, "Читатель")
        self.assertContains(page, "&lt;script&gt;")
        self.assertNotContains(page, '<script>alert("xss")</script>')
        client.get(url)
        self.assertEqual(Comment.objects.filter(post=self.posts[0]).count(), 1)

    def test_invalid_comment_and_unpublished_post(self):
        url = reverse("portfolio:post_detail", args=[self.posts[0].slug])
        response = self.client.post(url, {"name": "", "text": ""})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["comment_form"].errors)
        self.assertFalse(Comment.objects.exists())
        for post in (self.draft, self.future):
            response = self.client.post(
                reverse("portfolio:post_detail", args=[post.slug]),
                {"name": "Читатель", "text": "Привет"},
            )
            self.assertEqual(response.status_code, 404)
        self.assertFalse(Comment.objects.exists())

    def test_comments_can_be_managed_in_admin(self):
        comment = Comment.objects.create(post=self.posts[0], name="Гость", text="Спасибо")
        self.client.force_login(
            get_user_model().objects.create_superuser("comment-admin", password="test-password")
        )
        response = self.client.get(reverse("admin:portfolio_comment_changelist"))
        self.assertContains(response, comment.name)

    def test_comment_counts_on_blog_and_post(self):
        Comment.objects.create(post=self.posts[0], name="Аня", text="Первый", status=Comment.Status.PUBLISHED)
        Comment.objects.create(post=self.posts[0], name="Иван", text="Второй", status=Comment.Status.PUBLISHED)
        Comment.objects.create(post=self.posts[1], name="Гость", text="Привет", status=Comment.Status.PUBLISHED)
        Comment.objects.create(post=self.posts[0], name="Спам", text="Скрытый", status=Comment.Status.PENDING)
        response = self.client.get(reverse("portfolio:blog"))
        counts = {post.pk: post.comments_count for post in response.context["page_obj"]}
        self.assertEqual(counts[self.posts[0].pk], 2)
        self.assertEqual(counts[self.posts[1].pk], 1)
        self.assertEqual(counts[self.posts[2].pk], 0)
        self.assertContains(response, "Комментарии: 2")
        detail = self.client.get(reverse("portfolio:post_detail", args=[self.posts[0].slug]))
        self.assertContains(detail, "Комментарии: 2")
        self.assertNotContains(detail, "Скрытый")
        response = self.client.get(reverse("portfolio:blog"), {"q": "Запись 0"})
        self.assertEqual(response.context["page_obj"][0].comments_count, 2)

    def test_pending_comment_feedback_and_admin_publishes(self):
        url = reverse("portfolio:post_detail", args=[self.posts[0].slug])
        response = self.client.post(
            url, {"name": "Гость", "text": "https://example.com https://example.org"},
            follow=True,
        )
        self.assertContains(response, "Комментарий отправлен на модерацию.")
        self.assertNotContains(response, "https://example.org")
        self.assertContains(response, "Комментарии: 0")
        comment = Comment.objects.get(post=self.posts[0])
        self.assertEqual(comment.status, Comment.Status.PENDING)

        self.client.force_login(
            get_user_model().objects.create_superuser("moderator", password="test-password")
        )
        response = self.client.post(
            reverse("admin:portfolio_comment_changelist"),
            {"action": "publish_comments", "_selected_action": [comment.pk]},
        )
        self.assertEqual(response.status_code, 302)
        comment.refresh_from_db()
        self.assertEqual(comment.status, Comment.Status.PUBLISHED)
        page = self.client.get(url)
        self.assertContains(page, "https://example.org")
        self.assertContains(page, "Комментарии: 1")

    def test_blog_api_filters_pagination_and_publication(self):
        url = reverse("portfolio:api_posts")
        response = self.client.get(url, {"q": "запись", "year": str(self.now.year)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 5)
        self.assertEqual(len(response.json()["results"]), 3)
        self.assertEqual(response.json()["total_pages"], 2)
        self.assertNotIn("Черновик", response.content.decode())
        self.assertEqual(self.client.get(url, {"year": "bad"}).status_code, 400)
        for slug in ("draft", "future", "missing"):
            self.assertEqual(self.client.get(reverse("portfolio:api_post_detail", args=[slug])).status_code, 404)

    def test_blog_api_comment_csrf_moderation_and_safe_html(self):
        client = Client(enforce_csrf_checks=True)
        post = self.posts[0]
        post.body = '<p><strong>Важно</strong></p><script>alert(1)</script>'
        post.save()
        detail_url = reverse("portfolio:api_post_detail", args=[post.slug])
        comment_url = reverse("portfolio:api_post_comment", args=[post.slug])
        self.assertEqual(client.post(comment_url, {"name": "Гость", "text": "Привет"}).status_code, 403)
        client.get(reverse("portfolio:post_detail", args=[post.slug]))
        token = client.cookies["csrftoken"].value
        response = client.post(
            comment_url, {"name": "Гость", "text": "Привет"},
            content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "published")
        response = client.post(
            comment_url, {"name": "Спам", "text": "https://a.example https://b.example"},
            content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.json()["status"], "pending")
        self.assertNotIn("comment", response.json())
        response = client.post(
            comment_url, {"name": "", "text": ""},
            content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 400)
        body = client.get(detail_url).json()
        self.assertEqual(body["comments_count"], 1)
        self.assertEqual(len(body["comments"]), 1)
        self.assertIn("<strong>Важно</strong>", body["body"])
        self.assertNotIn("<script", body["body"])
        self.assertNotIn("Спам", str(body))
        self.assertEqual(client.post(
            reverse("portfolio:api_post_comment", args=["draft"]),
            {"name": "Гость", "text": "Привет"}, HTTP_X_CSRFTOKEN=token,
        ).status_code, 404)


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
