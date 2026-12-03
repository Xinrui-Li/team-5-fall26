"""Answering a contact request again reloads the page with a message (#218)."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from events.models import ContactRequest, Conversation, Event


class AnsweredTwiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.sender = User.objects.create_user("asker", "asker@example.com")
        cls.recipient = User.objects.create_user("answerer", "answerer@example.com")
        cls.event = Event.objects.create(
            guid="answered-twice", title="Park Walk", content_hash="a" * 64
        )

    def setUp(self):
        self.contact_request = ContactRequest.objects.create(
            event=self.event, sender=self.sender, recipient=self.recipient
        )
        self.client.force_login(self.recipient)

    def answer(self, action, **data):
        url = reverse(
            "respond_to_contact_request", args=[self.contact_request.pk, action]
        )
        return self.client.post(url, data, follow=True)

    def status(self):
        self.contact_request.refresh_from_db()
        return self.contact_request.status

    def test_accepting_twice_reloads_notifications_with_a_message(self):
        self.answer("accept", return_to="notifications")
        response = self.answer("accept", return_to="notifications")

        self.assertRedirects(response, reverse("notifications"))
        self.assertContains(response, "You already accepted this contact request.")
        self.assertEqual(self.status(), ContactRequest.Status.ACCEPTED)
        self.assertEqual(Conversation.objects.count(), 1)

    def test_accepting_twice_from_the_event_page_returns_there(self):
        self.answer("accept")
        response = self.answer("accept")

        self.assertRedirects(response, reverse("event_detail", args=[self.event.pk]))
        self.assertContains(response, "You already accepted this contact request.")

    def test_declining_after_accepting_keeps_the_first_answer(self):
        self.answer("accept")
        response = self.answer("decline")

        self.assertContains(response, "You already accepted this contact request.")
        self.assertEqual(self.status(), ContactRequest.Status.ACCEPTED)

    def test_accepting_after_declining_keeps_the_first_answer(self):
        self.answer("decline")
        response = self.answer("accept")

        self.assertContains(response, "You already declined this contact request.")
        self.assertEqual(self.status(), ContactRequest.Status.DECLINED)
        self.assertFalse(Conversation.objects.exists())

    def test_other_members_still_get_not_found(self):
        self.answer("accept")
        self.client.force_login(self.sender)

        self.assertEqual(self.answer("accept").status_code, 404)
