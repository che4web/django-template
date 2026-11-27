import nh3
from django import template
from django.utils.safestring import mark_safe


register = template.Library()


@register.filter
def rich_text(value):
    """Выводим только поддерживаемое редактором безопасное форматирование."""
    cleaned = nh3.clean(
        value or "",
        tags={"p", "br", "strong", "b", "em", "i", "a", "ul", "ol", "li", "h2", "h3", "h4"},
        attributes={"a": {"href", "title"}},
        url_schemes={"http", "https", "mailto"},
    )
    return mark_safe(cleaned)
