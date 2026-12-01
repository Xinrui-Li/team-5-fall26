"""Production settings keep session and CSRF cookies on HTTPS only (#245)."""

import importlib.util
import os
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "config" / "settings.py"


def load_settings(**env):
    """Load a separate copy of config/settings.py with the given environment."""
    spec = importlib.util.spec_from_file_location("settings_under_test", SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, env):
        spec.loader.exec_module(module)
    return module


class ProductionSecuritySettingsTests(SimpleTestCase):
    def test_production_marks_cookies_secure_and_sends_hsts(self):
        settings = load_settings(DJANGO_DEBUG="False")
        self.assertTrue(settings.SESSION_COOKIE_SECURE)
        self.assertTrue(settings.CSRF_COOKIE_SECURE)
        self.assertEqual(settings.SECURE_HSTS_SECONDS, 30 * 24 * 60 * 60)
        self.assertEqual(
            settings.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https")
        )

    def test_hsts_length_can_be_set_from_the_environment(self):
        settings = load_settings(DJANGO_DEBUG="False", DJANGO_HSTS_SECONDS="600")
        self.assertEqual(settings.SECURE_HSTS_SECONDS, 600)

    def test_local_development_keeps_plain_http_cookies(self):
        settings = load_settings(DJANGO_DEBUG="True")
        self.assertFalse(getattr(settings, "SESSION_COOKIE_SECURE", False))
        self.assertFalse(getattr(settings, "CSRF_COOKIE_SECURE", False))
        self.assertFalse(hasattr(settings, "SECURE_HSTS_SECONDS"))
