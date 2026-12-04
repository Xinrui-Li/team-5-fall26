"""Recommendations leave out events the member hosts (#224)."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from events.models import Event, SearchHistory
from events.recommendations import recommended_events


class OwnEventRecommendationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user("yogahost", "yogahost@example.com")
        cls.other = User.objects.create_user("yogafan", "yogafan@example.com")
        start = timezone.now() + timedelta(days=3)

        def event(guid, host):
            return Event.objects.create(
                guid=guid,
                title=f"Yoga {guid}",
                content_hash="a" * 64,
                start_time=start,
                end_time=start + timedelta(hours=1),
                host=host,
                registration_url="https://example.com/register",
            )

        cls.own = event("own", cls.host)
        cls.others = event("others", cls.other)
        cls.feed = event("feed", None)
        for user in (cls.host, cls.other):
            SearchHistory.objects.create(user=user, query="yoga", filters={})

    def test_own_event_is_left_out(self):
        self.assertCountEqual(recommended_events(self.host), [self.others, self.feed])

    def test_other_members_still_get_it(self):
        self.assertCountEqual(recommended_events(self.other), [self.own, self.feed])
