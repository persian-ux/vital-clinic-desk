from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.contrib.sessions.models import Session
from django.utils import timezone
from clinic.models import SecurityProfile, Membership
from clinic.services import audit


class Command(BaseCommand):
    help = "Operator-only MFA recovery after independently verifying identity; invalidates all sessions."

    def add_arguments(self, p):
        p.add_argument("username")
        p.add_argument("--reason", required=True)

    def handle(self, *args, **opts):
        if len(opts["reason"].strip()) < 12:
            raise CommandError(
                "Give an accountable recovery reason of at least 12 characters."
            )
        user = get_user_model().objects.get(username=opts["username"])
        if (
            input(f"Type RESET {user.username} after verifying identity: ")
            != "RESET " + user.username
        ):
            raise CommandError("Cancelled.")
        SecurityProfile.objects.filter(user=user).update(
            secret="", recovery=[], last_counter=-1
        )
        for session in Session.objects.filter(expire_date__gt=timezone.now()):
            if session.get_decoded().get("_auth_user_id") == str(user.pk):
                session.delete()
        for member in Membership.objects.filter(user=user):
            audit(None, member, "mfa.operator_recovery", opts["reason"])
        self.stdout.write(
            "MFA cleared and sessions revoked. Production privileged users must re-enrol on their next sign-in. Reset the password separately if it was compromised."
        )
