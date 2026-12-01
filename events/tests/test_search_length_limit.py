"""Search text is capped so long pastes don't turn into a raw 414 (#239)."""

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from events.natural_search import MAX_PROMPT_LENGTH


class SearchLengthLimitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("longsearch", "longsearch@example.com")

    def setUp(self):
        self.client.force_login(self.user)

    def test_search_box_has_a_max_length(self):
        for url in (reverse("search"), reverse("archived_events")):
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertContains(page, f'maxlength="{MAX_PROMPT_LENGTH}"')

    def test_long_query_is_cut_to_the_limit_with_a_message(self):
        page = self.client.get(
            reverse("search"), {"q": "park " * 200, "exact": "1"}, follow=True
        )
        self.assertEqual(page.status_code, 200)
        self.assertLessEqual(len(page.context["query"]), MAX_PROMPT_LENGTH)
        notes = [str(m) for m in get_messages(page.wsgi_request)]
        self.assertTrue(any("limited to" in note for note in notes))

    def test_normal_query_is_left_alone(self):
        page = self.client.get(reverse("search"), {"q": "yoga", "exact": "1"})
        self.assertEqual(page.context["query"], "yoga")
        notes = [str(m) for m in get_messages(page.wsgi_request)]
        self.assertFalse(any("limited to" in note for note in notes))
