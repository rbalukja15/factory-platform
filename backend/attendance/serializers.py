from rest_framework import serializers

from .models import Device


class DeviceSerializer(serializers.ModelSerializer):
    events_today = serializers.IntegerField(read_only=True)
    events_total = serializers.IntegerField(read_only=True)

    class Meta:
        model = Device
        fields = (
            "id",
            "name",
            "model",
            "is_active",
            "last_event_at",
            "last_backfill_at",
            "events_today",
            "events_total",
        )
        read_only_fields = fields
