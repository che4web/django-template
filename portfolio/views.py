from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import ContactForm


def home(request):
    return render(request, "portfolio/home.html")


def projects(request):
    return render(request, "portfolio/projects.html")


def city_guide(request):
    return render(request, "portfolio/city_guide.html")


def habit_tracker(request):
    return render(request, "portfolio/habit_tracker.html")


def contacts(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Спасибо! Сообщение отправлено.")
            return redirect("portfolio:contacts")
    else:
        form = ContactForm()

    return render(request, "portfolio/contacts.html", {"form": form})


def blog(request):
    return render(request, "portfolio/blog.html")
