from django.contrib import admin
from image_cropping import ImageCroppingMixin

from .models import Comment, ContactMessage, Post, Project, ProjectImage, SiteSetting


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ["key", "value"]
    search_fields = ["key", "value"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "slug", "published_at", "is_published"]
    list_filter = ["is_published", "published_at"]
    search_fields = ["title", "body"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["name", "post", "created_at"]
    list_filter = ["created_at"]
    search_fields = ["name", "text", "post__title"]
    readonly_fields = ["created_at"]


class ProjectImageInline(admin.TabularInline):
    model = ProjectImage
    extra = 1


@admin.register(Project)
class ProjectAdmin(ImageCroppingMixin, admin.ModelAdmin):
    list_display = ["title", "slug", "technology"]
    search_fields = ["title", "technology"]
    inlines = [ProjectImageInline]


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "created_at"]
    readonly_fields = ["created_at"]
