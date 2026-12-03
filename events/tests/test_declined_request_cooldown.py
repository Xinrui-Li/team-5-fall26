"""A declined contact request can't be re-sent straight away (#250)."""

from datetime import timedelta

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import ContactPermission, User
from events.contact_services import (
    DECLINED_REQUEST_COOLDOWN,
    create_contact_request,
)
from events.models import ContactRequest, Event, EventInterest, Notification


class DeclinedRequestCooldownTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        start = timezone.now() + timedelta(days=3)
        cls.event = Event.objects.create(
            guid="cooldown-event",
            title="Cooldown Walk",
            content_hash="k" * 64,
            start_time=start,
            end_time=start + timedelta(hours=2),
            status=Event.Status.UPCOMING,
        )
        cls.sender = User.objects.create_user(
            "persistent", "persistent@example.com", share_profile_with_attendees=True
        )
        cls.recipient = User.objects.create_user(
            "approver", "approver@example.com", share_profile_with_attendees=True
        )
        for member in (cls.sender, cls.recipient):
            EventInterest.objects.create(event=cls.event, user=member)

    def decline_first_request(self):
        first, created = create_contact_request(
            self.event, self.sender, self.recipient, "Hi"
        )
        self.assertTrue(created)
        self.client.force_login(self.recipient)
        self.client.post(
            reverse("respond_to_contact_request", args=[first.pk, "decline"])
        )
        first.refresh_from_db()
        self.assertEqual(first.status, ContactRequest.Status.DECLINED)
        self.client.force_login(self.sender)
        return first

    def notes(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]

    def test_service_returns_the_declined_request_during_cooldown(self):
        first = self.decline_first_request()
        again, created = create_contact_request(
            self.event, self.sender, self.recipient, "Please?"
        )
        self.assertFalse(created)
        self.assertEqual(again.pk, first.pk)
        self.assertEqual(ContactRequest.objects.count(), 1)

    def test_event_page_resend_is_refused_without_a_new_notification(self):
        self.decline_first_request()
        notices = Notification.objects.filter(recipient=self.recipient).count()
        response = self.client.post(
            reverse("send_contact_request", args=[self.event.pk, self.recipient.pk]),
            {"message": "Please reconsider"},
            follow=True,
        )
        self.assertEqual(ContactRequest.objects.count(), 1)
        self.assertEqual(
            Notification.objects.filter(recipient=self.recipient).count(), notices
        )
        self.assertTrue(
            any("another contact request yet" in n for n in self.notes(response))
        )

    def test_message_page_resend_is_refused(self):
        self.decline_first_request()
        response = self.client.post(
            reverse("message_user", args=[self.recipient.pk]),
            {"event": self.event.pk, "message": "Please reconsider"},
            follow=True,
        )
        self.assertEqual(ContactRequest.objects.count(), 1)
        retry_notes = [n for n in self.notes(response) if "Try again after" in n]
        self.assertTrue(retry_notes)
        # The sender isn't told that the other person declined.
        self.assertFalse(any("declined" in n.lower() for n in retry_notes))

    def test_direct_message_button_explains_the_wait(self):
        """Switching to open contact doesn't lift an earlier decline's wait."""
        self.decline_first_request()
        self.recipient.contact_permission = ContactPermission.OPEN
        self.recipient.save(update_fields=["contact_permission"])
        response = self.client.post(
            reverse("message_user", args=[self.recipient.pk]),
            {"direct": "1"},
            follow=True,
        )
        self.assertRedirects(
            response, reverse("message_user", args=[self.recipient.pk])
        )
        self.assertEqual(ContactRequest.objects.count(), 1)
        self.assertContains(response, "Try again after")

    def test_request_allowed_again_after_cooldown(self):
        first = self.decline_first_request()
        ContactRequest.objects.filter(pk=first.pk).update(
            updated_at=timezone.now() - DECLINED_REQUEST_COOLDOWN - timedelta(days=1)
        )
        again, created = create_contact_request(
            self.event, self.sender, self.recipient, "It's been a while"
        )
        self.assertTrue(created)
        self.assertEqual(again.status, ContactRequest.Status.PENDING)

    def test_recipient_can_still_contact_the_sender(self):
        self.decline_first_request()
        reverse_request, created = create_contact_request(
            self.event, self.recipient, self.sender, "Actually, hi"
        )
        self.assertTrue(created)
        self.assertEqual(reverse_request.sender, self.recipient)
