from django.contrib import admin
from image_cropping import ImageCroppingMixin

from .models import ContactMessage, Post, Project, ProjectImage, SiteSetting


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ["key", "value"]
    search_fields = ["key", "value"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "slug", "published_at", "is_published"]
    list_filter = ["is_published", "published_at"]
    search_fields = ["title", "body"]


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
