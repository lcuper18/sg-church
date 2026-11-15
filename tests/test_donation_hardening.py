"""
Online donations only exist where Stripe is configured, the webhook cannot be forged, and
Stripe's retries do not duplicate a donation.
"""

import hashlib
import hmac
import json
import time

import pytest
from django.test import Client
from django.urls import reverse

from finance.models import Donation


def signed(payload, secret):
    timestamp = int(time.time())
    digest = hmac.new(secret.encode(), f"{timestamp}.{payload}".encode(), hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def event(tenant, intent="pi_123"):
    return json.dumps({
        "id": "evt_1", "object": "event", "type": "checkout.session.completed",
        "data": {"object": {
            "id": "cs_1", "object": "checkout.session", "amount_total": 5000, "currency": "usd",
            "payment_intent": intent, "metadata": {"tenant_id": str(tenant.pk), "donor_email": "d@x.org"},
        }},
    })


@pytest.mark.django_db
class TestWebhook:
    def test_without_a_signing_secret_the_endpoint_does_not_exist(self, settings, tenant):
        settings.STRIPE_WEBHOOK_SECRET = ""
        payload = event(tenant)
        # A forger signing with the empty secret used to be accepted.
        response = Client().post(
            "/api/v1/webhooks/stripe/", payload, content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signed(payload, ""),
        )
        assert response.status_code == 404
        assert Donation.objects.count() == 0

    def test_a_bad_signature_is_refused(self, settings, tenant):
        settings.STRIPE_WEBHOOK_SECRET = "whsec_real"
        payload = event(tenant)
        response = Client().post(
            "/api/v1/webhooks/stripe/", payload, content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signed(payload, "whsec_other"),
        )
        assert response.status_code == 400 and Donation.objects.count() == 0

    def test_a_genuine_event_is_recorded_once_even_if_stripe_retries(self, settings, tenant):
        settings.STRIPE_WEBHOOK_SECRET = "whsec_real"
        payload = event(tenant)
        for _ in range(3):
            response = Client().post(
                "/api/v1/webhooks/stripe/", payload, content_type="application/json",
                HTTP_STRIPE_SIGNATURE=signed(payload, "whsec_real"),
            )
            assert response.status_code == 200
        assert Donation.objects.filter(stripe_payment_intent_id="pi_123").count() == 1


@pytest.mark.django_db
class TestPublicPage:
    def test_without_stripe_the_page_says_so_and_offers_no_form(self, settings, tenant):
        settings.STRIPE_SECRET_KEY = ""
        html = Client().get(reverse("donate_page"), {"church": tenant.subdomain}).content.decode()
        assert "no están disponibles" in html and 'id="donate-form"' not in html

    def test_with_stripe_the_form_is_there(self, settings, tenant):
        settings.STRIPE_SECRET_KEY = "sk_test_x"
        html = Client().get(reverse("donate_page"), {"church": tenant.subdomain}).content.decode()
        assert 'id="donate-form"' in html

    def test_posting_without_stripe_does_not_try_to_charge(self, settings, tenant):
        settings.STRIPE_SECRET_KEY = ""
        response = Client().post(reverse("donate_checkout"), {"church": tenant.subdomain, "amount": "10"}, follow=True)
        assert "no están disponibles" in response.content.decode()

    def test_stripe_error_text_is_not_shown_to_the_donor(self, settings, tenant, monkeypatch):
        import stripe

        settings.STRIPE_SECRET_KEY = "sk_test_x"

        def boom(*args, **kwargs):
            raise RuntimeError("secret internal detail acct_123")

        monkeypatch.setattr(stripe.checkout.Session, "create", boom)
        response = Client().post(
            reverse("donate_checkout"), {"church": tenant.subdomain, "amount": "10", "campaign": "<x>"}, follow=True
        )
        html = response.content.decode()
        assert "acct_123" not in html and "No se pudo iniciar el pago" in html
