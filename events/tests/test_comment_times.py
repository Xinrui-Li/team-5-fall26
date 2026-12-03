"""Comment, profile and rating times are shown in New York time (#226)."""

from datetime import datetime, timezone as dt_timezone

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from events.models import Event, EventInterest, EventPost, EventReply

# 11:30 PM on January 14 in New York, already January 15 in UTC.
LATE_EVENING = datetime(2099, 1, 15, 4, 30, tzinfo=dt_timezone.utc)


class NewYorkTimeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user(
            "nighttalker", "night@example.com", share_profile_with_attendees=True
        )
        cls.event = Event.objects.create(
            guid="late-evening",
            title="Stargazing",
            content_hash="a" * 64,
            start_time=LATE_EVENING,
            registration_url="https://example.com/register",
        )

    def test_comment_and_reply_times(self):
        post = EventPost.objects.create(
            event=self.event, author=self.member, body="Bring a blanket"
        )
        reply = EventReply.objects.create(post=post, author=self.member, body="Yes")
        EventPost.objects.filter(pk=post.pk).update(
            created_at=datetime(2026, 11, 26, 16, 17, tzinfo=dt_timezone.utc)
        )
        EventReply.objects.filter(pk=reply.pk).update(
            created_at=datetime(2026, 11, 27, 2, 5, tzinfo=dt_timezone.utc)
        )

        page = self.client.get(reverse("event_detail", args=[self.event.pk]))

        self.assertContains(page, "Posted Nov 26, 2026, 11:17 AM")
        self.assertContains(page, "Nov 26, 2026, 9:05 PM")
        self.assertNotContains(page, "4:17 PM")
        self.assertNotContains(page, "Nov 27, 2026")

    def test_interested_event_time_on_a_profile(self):
        EventInterest.objects.create(event=self.event, user=self.member)
        self.client.force_login(self.member)

        page = self.client.get(reverse("public_profile", args=[self.member.username]))

        self.assertContains(page, "Jan 14, 2099, 11:30 PM")
        self.assertNotContains(page, "Jan 15, 2099")
