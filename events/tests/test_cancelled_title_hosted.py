"""A hosted event titled "Cancelled ..." is not cancelled (#237, #256)."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from events.models import Event, SearchHistory, feed_cancelled_title_q
from events.recommendations import recommended_events


class CancelledTitleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user("titlehost", "titlehost@example.com")
        cls.viewer = User.objects.create_user("titleviewer", "titleviewer@example.com")
        start = timezone.now() + timedelta(days=3)
        common = {
            "start_time": start,
            "end_time": start + timedelta(hours=2),
            "status": Event.Status.UPCOMING,
            "categories": "Arts & Culture",
            "borough": Event.Borough.MANHATTAN,
        }
        cls.hosted = Event.objects.create(
            guid="hosted-cancelled-title",
            title="Cancelled Plans, New Beginnings",
            content_hash="a" * 64,
            host=cls.host,
            **common,
        )
        cls.feed = Event.objects.create(
            guid="feed-cancelled-title",
            title="  CANCELLED: Plans in the Park",
            content_hash="b" * 64,
            **common,
        )

    def test_hosted_event_with_cancelled_title_stays_open(self):
        self.assertFalse(self.hosted.is_cancelled)
        self.assertTrue(self.hosted.is_open)

    def test_feed_event_with_cancelled_title_is_still_cancelled(self):
        self.assertTrue(self.feed.is_cancelled)

    def test_host_cancelled_status_still_counts(self):
        self.hosted.status = Event.Status.CANCELLED
        self.assertTrue(self.hosted.is_cancelled)

    def test_query_helper_matches_only_feed_titles(self):
        matched = set(Event.objects.filter(feed_cancelled_title_q()))
        self.assertEqual(matched, {self.feed})

    def test_hosted_event_page_offers_registration(self):
        self.client.force_login(self.viewer)
        page = self.client.get(reverse("event_detail", args=[self.hosted.pk]))
        self.assertTrue(page.context["event_accepts_registration"])
        self.assertFalse(page.context["host_cancelled"])

    def test_viewer_can_register_for_hosted_event(self):
        self.client.force_login(self.viewer)
        self.client.post(reverse("event_register", args=[self.hosted.pk]))
        self.assertTrue(self.hosted.registrations.filter(user=self.viewer).exists())

    def test_recommendations_skip_feed_cancelled_title_with_leading_space(self):
        SearchHistory.objects.create(user=self.viewer, query="plans", filters={})
        recommended = recommended_events(self.viewer)
        self.assertIn(self.hosted, recommended)
        self.assertNotIn(self.feed, recommended)
