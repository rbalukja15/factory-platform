from rest_framework import serializers, viewsets

from core.scoping import CompanyScopedMixin

from .models import Widget


class WidgetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Widget
        fields = ("id", "name", "company")
        read_only_fields = ("id",)
        # Writable on purpose, as a careless real serializer might be: the mixin,
        # not the serializer, must keep records in the user's company.
        extra_kwargs = {"company": {"required": False}}  # noqa: RUF012


class WidgetViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = Widget.objects.all()
    serializer_class = WidgetSerializer
