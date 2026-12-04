"""The per-address rate limit can't be dodged with a made-up address (#254)."""

import json
from unittest import mock

from django.core.cache import cache
from django.test import Client, RequestFactory, SimpleTestCase, TestCase
from django.test import override_settings
from django.urls import reverse

from chatbot.tests.helpers import text_response
from chatbot.views import client_ip


class ClientIpTests(SimpleTestCase):
    """Only the address added by our own proxy, the last one, is used."""

    def ip(self, **headers):
        return client_ip(RequestFactory().get("/", REMOTE_ADDR="127.0.0.1", **headers))

    def test_address_added_by_the_proxy_is_used(self):
        self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR="203.0.113.7"), "203.0.113.7")

    def test_addresses_sent_by_the_visitor_are_ignored(self):
        for sent in ("1.1.1.1", "1.1.1.1, 2.2.2.2", "not an address", ""):
            with self.subTest(sent=sent):
                header = f"{sent}, 203.0.113.7"
                self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR=header), "203.0.113.7")

    def test_connection_address_is_used_without_a_proxy(self):
        self.assertEqual(self.ip(), "127.0.0.1")


@override_settings(CHATBOT_ENABLED=True, GEMINI_API_KEY="test-key")
@mock.patch("chatbot.views.IP_RATE_LIMIT", 3)
@mock.patch("chatbot.gemini.generate_content", return_value=text_response("Hi"))
class SpoofedAddressTests(TestCase):
    """Each request comes from a new session, as from a script without cookies."""

    def setUp(self):
        cache.clear()

    def send(self, forwarded):
        return (
            Client()
            .post(
                reverse("chatbot:message"),
                json.dumps({"message": "Hi"}),
                content_type="application/json",
                HTTP_X_FORWARDED_FOR=forwarded,
            )
            .status_code
        )

    def test_changing_the_sent_address_does_not_reset_the_limit(self, generate):
        statuses = [self.send(f"198.51.100.{n}, 203.0.113.7") for n in range(5)]
        self.assertEqual(statuses, [200, 200, 200, 429, 429])

    def test_visitors_at_other_addresses_are_counted_separately(self, generate):
        statuses = [self.send(f"1.1.1.1, 203.0.113.{n}") for n in range(5)]
        self.assertEqual(statuses, [200] * 5)
