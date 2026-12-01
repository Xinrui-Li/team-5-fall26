"""Similar-event discovery can't be saved on while sharing is off (#249)."""

import importlib

from django.apps import apps
from django.test import TestCase
from django.urls import reverse

from accounts.forms import AccountSettingsForm
from accounts.models import User

migration = importlib.import_module(
    "accounts.migrations.0010_similar_events_needs_sharing"
)


class SimilarEventsNeedsSharingTests(TestCase):
    def setUp(self):
        self.member = User.objects.create_user("privacyuser", "privacy@example.com")

    def save(self, **data):
        form = AccountSettingsForm(data, instance=self.member)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.member.refresh_from_db()

    def test_discovery_is_saved_off_when_sharing_is_off(self):
        self.save(discoverable_for_similar_events="on")
        self.assertFalse(self.member.share_profile_with_attendees)
        self.assertFalse(self.member.discoverable_for_similar_events)

    def test_discovery_stays_on_with_sharing(self):
        self.save(
            share_profile_with_attendees="on", discoverable_for_similar_events="on"
        )
        self.assertTrue(self.member.discoverable_for_similar_events)

    def test_settings_page_loads_the_toggle_script(self):
        self.client.force_login(self.member)
        page = self.client.get(reverse("account_settings"))
        self.assertContains(page, "accounts/privacy-options.js")

    def test_migration_turns_off_saved_inconsistent_accounts(self):
        User.objects.filter(pk=self.member.pk).update(
            share_profile_with_attendees=False, discoverable_for_similar_events=True
        )
        sharer = User.objects.create_user(
            "sharer",
            "sharer@example.com",
            share_profile_with_attendees=True,
            discoverable_for_similar_events=True,
        )
        migration.turn_off_unshared_discovery(apps, None)
        self.member.refresh_from_db()
        sharer.refresh_from_db()
        self.assertFalse(self.member.discoverable_for_similar_events)
        self.assertTrue(sharer.discoverable_for_similar_events)
