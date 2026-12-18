"""Company scoping for the API.

Every DRF view under /api/ that reads business data uses `CompanyScopedMixin`,
so a user only ever sees, creates or changes records of their own company.
`core/tests/test_scoping.py` fails when a view under /api/ does neither this
nor appear on its short list of views that hold no company data.
"""

from django.core.exceptions import ImproperlyConfigured
from rest_framework.exceptions import PermissionDenied

from .models import CompanyScopedModel


class CompanyScopedMixin:
    """Filter querysets by the request user's company and stamp it on writes.

    `company` is always the user's, whatever the request body says.

    This scopes the record itself, not its links: a related field such as
    `PrimaryKeyRelatedField(queryset=Order.objects.all())` would accept another
    company's id. Related fields to scoped models must limit their queryset to
    the user's company (a shared field and a test arrive with the first such link).
    """

    def get_queryset(self):
        queryset = super().get_queryset()
        if not issubclass(queryset.model, CompanyScopedModel):
            raise ImproperlyConfigured(
                f"{type(self).__name__}: {queryset.model.__name__} is not a CompanyScopedModel"
            )
        return queryset.for_user(self.request.user)

    def perform_create(self, serializer) -> None:
        company = getattr(self.request.user, "company", None)  # type: ignore[attr-defined]
        if company is None:
            raise PermissionDenied("This user is not assigned to a company.")
        serializer.save(company=company)

    def perform_update(self, serializer) -> None:
        # The object came through get_queryset, so it is already the user's company;
        # passing it again keeps a serializer from moving a record to another one.
        serializer.save(company=serializer.instance.company)
