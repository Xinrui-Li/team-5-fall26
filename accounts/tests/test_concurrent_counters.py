"""Simultaneous requests are all counted by the shared counters (#201)."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import sleep
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test import Client, TransactionTestCase
from django.urls import reverse

from accounts.models import User
from accounts.views import LOCKOUT_THRESHOLD, CustomLoginView
from chatbot.views import over_limit


class SlowCache:
    """The real cache, pausing after each read so other requests catch up."""

    def get(self, *args):
        value = cache.get(*args)
        sleep(0.05)
        return value

    def __getattr__(self, name):
        return getattr(cache, name)


class ConcurrentCounterTests(TransactionTestCase):
    """Use a separate database connection per request, as the server does."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        for view_cache in ("accounts.views.cache", "chatbot.views.cache"):
            patcher = patch(view_cache, SlowCache())
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_together(self, task, times):
        """Run ``task`` in ``times`` threads that all start at once."""
        barrier = Barrier(times)

        def run():
            try:
                barrier.wait(timeout=10)
                return task()
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=times) as executor:
            futures = [executor.submit(run) for _ in range(times)]
            return [future.result(timeout=30) for future in futures]

    def test_every_assistant_request_is_counted(self):
        results = self.run_together(lambda: over_limit("together", 5), 12)

        self.assertEqual(cache.get("chatbot-rate:together")[0], 12)
        self.assertEqual(results.count(False), 5)
        self.assertEqual(results.count(True), 7)

    def test_every_failed_login_is_counted(self):
        user = User.objects.create_user("together", "together@example.com", "right")
        view = CustomLoginView()
        subject = view._account_subject(user.pk)
        url = reverse("login")

        def fail():
            return (
                Client()
                .post(url, {"username": "together", "password": "wrong"})
                .status_code
            )

        statuses = self.run_together(fail, LOCKOUT_THRESHOLD - 1)

        self.assertEqual(set(statuses), {200})
        self.assertEqual(
            cache.get(view._get_attempt_key(subject)), LOCKOUT_THRESHOLD - 1
        )
        self.assertIsNone(cache.get(view._get_lock_expiry_key(subject)))

        fail()
        self.assertIsNotNone(cache.get(view._get_lock_expiry_key(subject)))
