from django.db import models


class ContactMessage(models.Model):
    name = models.CharField("Имя", max_length=100)
    email = models.EmailField("Электронная почта")
    message = models.TextField("Сообщение", max_length=2000)
    created_at = models.DateTimeField("Дата отправки", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "сообщение"
        verbose_name_plural = "сообщения"

    def __str__(self):
        return self.name
