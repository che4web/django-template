import re
from datetime import timedelta

from django.utils import timezone

from .models import Comment


# Учебные правила, а не полноценный антиспам.
MAX_LINKS = 1
SUSPICIOUS_PHRASES = ("бесплатный выигрыш", "купить подписчиков")
DUPLICATE_WINDOW = timedelta(hours=24)
LINK_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


def create_comment(*, post, name, text):
    """Сохранить проверенные формой данные и определить статус комментария."""
    name = name.strip()
    text = text.strip()
    has_many_links = len(LINK_PATTERN.findall(text)) > MAX_LINKS
    has_suspicious_phrase = any(phrase in text.casefold() for phrase in SUSPICIOUS_PHRASES)
    is_duplicate = Comment.objects.filter(
        post=post, text=text, created_at__gte=timezone.now() - DUPLICATE_WINDOW
    ).exists()

    status = (
        Comment.Status.PENDING
        if has_many_links or has_suspicious_phrase or is_duplicate
        else Comment.Status.PUBLISHED
    )
    return Comment.objects.create(post=post, name=name, text=text, status=status)
