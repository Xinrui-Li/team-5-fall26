"""Typing an event's exact title finds that event (#241)."""

from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from events.models import Event
from events.natural_search import Interpretation

# What the assistant returned in #241: the title read as a festival search.
FESTIVAL_READING = Interpretation(keywords="Winter Lantern", categories=["festivals"])


class ExactTitleSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user("lanternhost", "lanternhost@example.com")
        start = timezone.now() + timedelta(days=5)
        cls.event = Event.objects.create(
            guid="winter-lantern",
            title="Winter Lantern Festival",
            content_hash="w" * 64,
            host=cls.host,
            start_time=start,
            end_time=start + timedelta(hours=3),
            status=Event.Status.UPCOMING,
            categories="Arts & Culture",
            borough=Event.Borough.MANHATTAN,
        )

    @mock.patch("events.natural_search.interpret", return_value=FESTIVAL_READING)
    def test_typed_exact_title_is_not_rewritten(self, interpret):
        page = self.client.get(
            reverse("search"), {"q": "Winter Lantern Festival", "nl": ""}
        )
        self.assertEqual(page.status_code, 200)
        self.assertIn(self.event, page.context["events"])
        interpret.assert_not_called()

    def test_title_match_ignores_case(self):
        page = self.client.get(
            reverse("search"), {"q": "winter lantern festival", "nl": ""}
        )
        self.assertEqual(page.status_code, 200)
        self.assertIn(self.event, page.context["events"])

    @mock.patch("events.natural_search.interpret", return_value=FESTIVAL_READING)
    def test_other_prompts_are_still_interpreted(self, interpret):
        page = self.client.get(reverse("search"), {"q": "Winter Lantern", "nl": ""})
        self.assertEqual(page.status_code, 302)
        self.assertIn("asked=", page.url)
