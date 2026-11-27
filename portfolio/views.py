import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie

from .forms import CommentForm, ContactForm, PostForm
from .models import Comment, Post, Project
from .services import create_comment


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
    posts = Post.objects.filter(is_published=True, published_at__lte=timezone.now()).annotate(
        comments_count=Count("comments", filter=Q(comments__status=Comment.Status.PUBLISHED))
    ).order_by("-published_at", "-id")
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


@ensure_csrf_cookie
def post_detail(request, slug):
    post = get_object_or_404(
        Post.objects.annotate(
            comments_count=Count("comments", filter=Q(comments__status=Comment.Status.PUBLISHED))
        ),
        slug=slug, is_published=True, published_at__lte=timezone.now()
    )
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = create_comment(post=post, **form.cleaned_data)
            if comment.status == Comment.Status.PUBLISHED:
                messages.success(request, "Комментарий опубликован.")
            else:
                messages.info(request, "Комментарий отправлен на модерацию.")
            return redirect(reverse("portfolio:post_detail", args=[post.slug]) + "#comments")
    else:
        form = CommentForm()
    return render(
        request, "portfolio/post_detail.html",
        {
            "post": post,
            "comments": post.comments.filter(status=Comment.Status.PUBLISHED),
            "comment_form": form,
        },
    )


@login_required
def account(request):
    posts = Post.objects.filter(author=request.user)
    return render(request, "portfolio/account.html", {"posts": posts, "now": timezone.now()})


@login_required
def post_create(request):
    form = PostForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        messages.success(request, "Статья сохранена.")
        return redirect("portfolio:account")
    return render(request, "portfolio/post_form.html", {"form": form, "creating": True})


@login_required
def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    form = PostForm(request.POST if request.method == "POST" else None, instance=post)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Статья сохранена.")
        return redirect("portfolio:account")
    return render(request, "portfolio/post_form.html", {"form": form, "post": post})


@login_required
def post_preview(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    return render(request, "portfolio/post_detail.html", {"post": post, "preview": True})
