from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Company, User
from .permissions import Capability, capabilities_of


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ("id", "name", "nipt", "timezone", "locale")
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    """The signed-in user, with what they may do so the app can hide the rest."""

    company = CompanySerializer(read_only=True, allow_null=True)
    capabilities = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "language",
            "company",
            "capabilities",
        )
        # Only the language is the user's own to change; role and company are an admin's.
        read_only_fields = ("id", "email", "first_name", "last_name", "role", "company")

    @extend_schema_field(
        serializers.ListField(child=serializers.ChoiceField(choices=[c.value for c in Capability]))
    )
    def get_capabilities(self, user) -> list[str]:
        return sorted(capabilities_of(user))


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, style={"input_type": "password"})


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False, style={"input_type": "password"})
