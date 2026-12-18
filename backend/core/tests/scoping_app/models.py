from django.db import models

from core.models import CompanyScopedModel


class Widget(CompanyScopedModel):
    name = models.CharField(max_length=50)

    class Meta:
        ordering = ("name",)
