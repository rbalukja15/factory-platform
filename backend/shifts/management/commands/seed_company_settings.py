from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from core.models import Company
from shifts.seed import seed_company

MIN_YEAR, MAX_YEAR = 1900, 2099


def company_year(company: Company) -> int:
    """This year where the factory is: near New Year the server's date can be a day off."""
    return timezone.now().astimezone(company.tz).year


class Command(BaseCommand):
    help = (
        "Add the starting shift templates, detection settings and public holidays to a "
        "company. Run it once after creating the company; running it again adds nothing "
        "that exists."
    )

    def add_arguments(self, parser):
        parser.add_argument("company", help="The company's id.")
        parser.add_argument(
            "--year",
            type=int,
            choices=range(MIN_YEAR, MAX_YEAR + 1),
            metavar=f"{MIN_YEAR}-{MAX_YEAR}",
            action="append",
            help="Holidays for this year; repeat for more. Default: this year and the next.",
        )

    def handle(self, *args, company, year, **options):
        try:
            found = Company.objects.get(pk=company)
        except (Company.DoesNotExist, ValidationError, ValueError):
            raise CommandError(f"No company with id {company!r}.") from None
        this_year = company_year(found)
        years = year or [this_year, this_year + 1]
        added, switched_off = seed_company(found, years, actor="seed_company_settings")
        if added:
            self.stdout.write(f"Added {added} rows for {found.name}.")
        if switched_off:
            self.stdout.write(f"Switched off {switched_off} old shift rows (code D).")
        if not (added or switched_off):
            self.stdout.write(f"{found.name} already has them: nothing to add.")
