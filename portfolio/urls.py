from django.urls import path
from django.contrib.auth import views as auth_views

from . import api, views
from .forms import AuthorLoginForm


app_name = "portfolio"

urlpatterns = [
    path("api/posts/", api.post_list, name="api_posts"),
    path("api/posts/<slug:slug>/", api.post_detail, name="api_post_detail"),
    path("api/posts/<slug:slug>/comments/", api.post_comment, name="api_post_comment"),
    path("", views.home, name="home"),
    path("projects/", views.projects, name="projects"),
    path("projects/<slug:slug>/", views.project_detail, name="project_detail"),
    path("contacts/", views.contacts, name="contacts"),
    path("blog/", views.blog, name="blog"),
    path("blog/<slug:slug>/", views.post_detail, name="post_detail"),
    path("account/login/", auth_views.LoginView.as_view(
        template_name="portfolio/login.html", authentication_form=AuthorLoginForm
    ), name="login"),
    path("account/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("account/", views.account, name="account"),
    path("account/posts/new/", views.post_create, name="post_create"),
    path("account/posts/<int:pk>/edit/", views.post_edit, name="post_edit"),
    path("account/posts/<int:pk>/preview/", views.post_preview, name="post_preview"),
]
