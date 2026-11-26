from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ContactForm
from .models import Project


def home(request):
    return render(request, "portfolio/home.html", {"projects": Project.objects.all()})


def projects(request):
    return render(request, "portfolio/projects.html", {"projects": Project.objects.all()})


def project_detail(request, slug):
    project = get_object_or_404(Project, slug=slug)
    return render(request, "portfolio/project_detail.html", {"project": project})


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
