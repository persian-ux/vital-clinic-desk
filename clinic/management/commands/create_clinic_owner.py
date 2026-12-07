import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify
from clinic import models as M, services as S


class Command(BaseCommand):
    help = "Interactively create a new clinic and its first owner; never changes an existing account."

    def handle(self, *args, **options):
        name = input("Clinic name: ").strip()
        slug = slugify(input("Public clinic slug (letters/numbers/hyphens): ").strip())
        username = input("Owner username: ").strip()
        email = input("Owner email (optional): ").strip()
        if not name or not slug or not username:
            raise CommandError("Clinic name, slug and username are required.")
        if (
            M.Organisation.objects.filter(slug=slug).exists()
            or get_user_model().objects.filter(username=username).exists()
        ):
            raise CommandError(
                "Clinic slug or username already exists. No changes made."
            )
        password = getpass.getpass("Owner password (12+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            raise CommandError("Passwords do not match.")
        user = get_user_model()(username=username, email=email)
        try:
            validate_password(password, user)
            user.full_clean(exclude=["password"])
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages))
        with transaction.atomic():
            user.set_password(password)
            user.save()
            org = M.Organisation.objects.create(
                name=name, slug=slug, reminders=[1440, 120]
            )
            branch = M.Branch.objects.create(organisation=org, name="Main clinic")
            member = M.Membership.objects.create(
                organisation=org, user=user, role="owner"
            )
            member.branches.add(branch)
            S.audit(member, member, "clinic.initialise")
        self.stdout.write(
            self.style.SUCCESS(
                "Clinic and owner created. Sign in, configure services/doctors/hours and enrol an authenticator under Account security."
            )
        )
