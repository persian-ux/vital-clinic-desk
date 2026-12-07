import hashlib, time, secrets
import pyotp
from cryptography.fernet import Fernet
from django.conf import settings
from django.db import transaction, IntegrityError
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from datetime import timedelta
from .models import Throttle, SecurityProfile


def throttle(key, limit=30, seconds=60):
    digest = hashlib.sha256(key.encode()).hexdigest()
    try:
        with transaction.atomic():
            row, _ = Throttle.objects.get_or_create(key=digest)
            row = Throttle.objects.select_for_update().get(pk=row.pk)
            if timezone.now() - row.start > timedelta(seconds=seconds):
                row.count = 0
                row.start = timezone.now()
            row.count += 1
            row.save()
            return row.count <= limit
    except IntegrityError:
        return False


def encrypt(value):
    return Fernet(settings.ENCRYPTION_KEY.encode()).encrypt(value.encode()).decode()


def decrypt(value):
    return Fernet(settings.ENCRYPTION_KEY.encode()).decrypt(value.encode()).decode()


@transaction.atomic
def verify_mfa(user, code):
    p = SecurityProfile.objects.select_for_update().filter(user=user).first()
    if not p or not p.secret:
        return False
    code = code.strip()
    if len(code) > 128:
        return False
    otp = pyotp.TOTP(decrypt(p.secret))
    now = int(time.time()) // 30
    for counter in [now - 1, now, now + 1]:
        if counter > p.last_counter and secrets.compare_digest(
            otp.at(counter * 30), code
        ):
            p.last_counter = counter
            p.save(update_fields=["last_counter"])
            return True
    for digest in p.recovery:
        if check_password(code, digest):
            p.recovery.remove(digest)
            p.save(update_fields=["recovery"])
            return True
    return False


def mfa_stamp(encrypted_secret):
    from django.utils.crypto import salted_hmac
    return salted_hmac("vital.mfa.session", encrypted_secret).hexdigest()


def mark_mfa_verified(request, user):
    profile = SecurityProfile.objects.get(user=user)
    request.session["mfa_stamp"] = mfa_stamp(profile.secret)
    request.session["mfa_verified_at"] = timezone.now().timestamp()
