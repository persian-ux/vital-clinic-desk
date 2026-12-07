import os
from django.test.runner import DiscoverRunner
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class SafeRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        database = settings.DATABASES["default"]
        name = database["TEST"]["NAME"]
        if (
            os.getenv("VITAL_TEST_ALLOW") != "1"
            or name == database["NAME"]
            or not name.startswith("test_")
        ):
            raise ImproperlyConfigured(
                "Use run_tests.cmd or scripts/run_tests.py with an isolated test_ database. Runtime data must never be used by tests."
            )
        return super().setup_databases(**kwargs)
