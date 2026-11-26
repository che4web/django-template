import re

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import ContactForm
from .models import Post, Project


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
    posts = Post.objects.filter(is_published=True, published_at__lte=timezone.now())
    years = posts.dates("published_at", "year", order="DESC")
    query = request.GET.get("q", "").strip()
    year = request.GET.get("year", "").strip()
    if query:
        pattern = re.escape(query)
        posts = posts.filter(Q(title__iregex=pattern) | Q(body__iregex=pattern))
    if len(year) == 4 and year.isascii() and year.isdigit() and 1 <= int(year) <= 9999:
        posts = posts.filter(published_at__year=int(year))
    else:
        year = ""
    page = Paginator(posts, 3).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    params.pop("q", None)
    params.pop("year", None)
    if query:
        params["q"] = query
    if year:
        params["year"] = year
    return render(
        request,
        "portfolio/blog.html",
        {
            "page_obj": page,
            "query": query,
            "year": year,
            "years": years,
            "filter_params": params.urlencode(),
        },
    )


def post_detail(request, slug):
    post = get_object_or_404(
        Post, slug=slug, is_published=True, published_at__lte=timezone.now()
    )
    return render(request, "portfolio/post_detail.html", {"post": post})
