from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Role, User, UserRole


class Command(BaseCommand):
    help = "Create or reset the development demo administrator account."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--email", default=settings.DEMO_ADMIN_EMAIL)
        parser.add_argument("--password", default=settings.DEMO_ADMIN_PASSWORD)

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        email = str(options["email"]).strip().lower()
        password = str(options["password"])
        if not email or not password:
            self.stderr.write(self.style.ERROR("Demo email and password must be configured."))
            return

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"display_name": "Demo Administrator"},
        )
        user.display_name = user.display_name or "Demo Administrator"
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()

        administrator_role = Role.objects.filter(name="System Administrator").first()
        if administrator_role is not None:
            UserRole.objects.get_or_create(user=user, role=administrator_role)

        verb = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{verb} demo administrator {email}."))
