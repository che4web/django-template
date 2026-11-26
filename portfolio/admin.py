from django.contrib import admin
from image_cropping import ImageCroppingMixin

from .models import ContactMessage, Project, ProjectImage, SiteSetting


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ["key", "value"]
    search_fields = ["key", "value"]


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
