from django.urls import path

from . import views


app_name = "portfolio"

urlpatterns = [
    path("", views.home, name="home"),
    path("projects/", views.projects, name="projects"),
    path("projects/city-guide/", views.city_guide, name="city_guide"),
    path("projects/habit-tracker/", views.habit_tracker, name="habit_tracker"),
    path("contacts/", views.contacts, name="contacts"),
    path("blog/", views.blog, name="blog"),
]
