import re

import django_filters
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.html import strip_tags
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .forms import CommentForm
from .models import Comment, Post
from .services import create_comment
from .templatetags.portfolio_filters import rich_text


def published_posts():
    return Post.objects.filter(is_published=True, published_at__lte=timezone.now()).annotate(
        comments_count=Count("comments", filter=Q(comments__status=Comment.Status.PUBLISHED))
    ).order_by("-published_at", "-id")


class PostFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search")
    year = django_filters.CharFilter(method="filter_year")

    class Meta:
        model = Post
        fields = ["q", "year"]

    def search(self, queryset, name, value):
        pattern = re.escape(value.strip())
        return queryset.filter(Q(title__iregex=pattern) | Q(body__iregex=pattern))

    def filter_year(self, queryset, name, value):
        value = value.strip()
        if len(value) != 4 or not value.isascii() or not value.isdigit() or not 1 <= int(value) <= 9999:
            raise DjangoValidationError("Введите год из четырёх цифр.")
        return queryset.filter(published_at__year=int(value))


class PostSerializer(serializers.ModelSerializer):
    comments_count = serializers.IntegerField(read_only=True)
    excerpt = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = ["slug", "title", "published_at", "comments_count", "excerpt"]

    def get_excerpt(self, obj):
        words = strip_tags(obj.body).split()
        return " ".join(words[:30]) + ("…" if len(words) > 30 else "")


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ["name", "text", "created_at"]


class BlogPagination(PageNumberPagination):
    page_size = 3


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def post_list(request):
    queryset = published_posts()
    years = [date.year for date in queryset.dates("published_at", "year", order="DESC")]
    post_filter = PostFilter(request.query_params, queryset=queryset)
    if not post_filter.is_valid():
        raise ValidationError(post_filter.errors)
    try:
        filtered = post_filter.qs
    except DjangoValidationError as error:
        raise ValidationError({"year": error.messages}) from error
    paginator = BlogPagination()
    page = paginator.paginate_queryset(filtered, request)
    result = paginator.get_paginated_response(PostSerializer(page, many=True).data)
    result.data["years"] = years
    result.data["total_pages"] = paginator.page.paginator.num_pages
    result.data["page"] = paginator.page.number
    return result


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def post_detail(request, slug):
    post = get_object_or_404(published_posts(), slug=slug)
    data = PostSerializer(post).data
    data["body"] = str(rich_text(post.body))
    data["comments"] = CommentSerializer(
        post.comments.filter(status=Comment.Status.PUBLISHED), many=True
    ).data
    return Response(data)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@csrf_protect
def post_comment(request, slug):
    post = get_object_or_404(published_posts(), slug=slug)
    form = CommentForm(request.data)
    if not form.is_valid():
        return Response({"errors": form.errors}, status=400)
    comment = create_comment(post=post, **form.cleaned_data)
    if comment.status == Comment.Status.PENDING:
        return Response({"status": "pending", "message": "Комментарий отправлен на модерацию."}, status=201)
    return Response(
        {"status": "published", "message": "Комментарий опубликован.", "comment": CommentSerializer(comment).data},
        status=201,
    )
