from rest_framework import serializers, viewsets

from core.scoping import CompanyScopedMixin

from .models import Widget


class WidgetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Widget
        fields = ("id", "name", "company")
        read_only_fields = ("id", "company")


class WidgetViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = Widget.objects.all()
    serializer_class = WidgetSerializer
