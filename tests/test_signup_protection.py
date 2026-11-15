"""
Creating a church is public, so it is protected: the wizard only creates on a POST, the password
is validated and never kept in the session, a connection can create only a few churches per hour,
and the whole thing can be closed (always closed on a single-church install that already has its church).
"""

import pytest
from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.test import Client
from django.urls import reverse

from members.models import User
from tenants.models import Tenant

GOOD = "Una-Clave-Bien-Larga-2027"


@pytest.fixture(autouse=True)
def fresh_cache():
    cache.clear()
    yield
    cache.clear()


def walk(client, name="Iglesia Nueva", email="pastor@nueva.org", password=GOOD, **settings_extra):
    client.post(reverse("onboarding_church"), {"name": name, "country": "CR", "city": "San José"})
    admin = client.post(reverse("onboarding_admin"), {
        "first_name": "Ana", "last_name": "Pastora", "email": email,
        "password": password, "password_confirm": password, "terms": "on",
    })
    if admin.status_code != 302:
        return admin
    return client.post(reverse("onboarding_settings"), {"currency": "USD", "timezone": "America/Costa_Rica", **settings_extra})


@pytest.mark.django_db
class TestWizard:
    def test_the_whole_wizard_still_works(self):
        client = Client()
        response = walk(client)
        assert response.status_code == 302 and response.url == reverse("dashboard")
        tenant = Tenant.objects.get(name="Iglesia Nueva")
        user = User.objects.get(email="pastor@nueva.org")
        assert user.tenant == tenant and user.role == "admin" and user.check_password(GOOD)
        assert "_auth_user_id" in client.session

    def test_opening_the_complete_address_creates_nothing(self):
        client = Client()
        client.post(reverse("onboarding_church"), {"name": "Solo GET"})
        client.post(reverse("onboarding_admin"), {
            "first_name": "A", "last_name": "B", "email": "a@b.org",
            "password": GOOD, "password_confirm": GOOD, "terms": "on",
        })
        session = client.session
        session["onboarding_settings"] = {"currency": "USD", "timezone": "America/Costa_Rica"}  # everything collected
        session.save()
        before = Tenant.objects.count()
        response = client.get(reverse("onboarding_complete_setup"))
        assert response.status_code == 302 and Tenant.objects.count() == before

    def test_the_password_is_never_stored_in_the_session(self):
        client = Client()
        client.post(reverse("onboarding_church"), {"name": "Iglesia X"})
        client.post(reverse("onboarding_admin"), {
            "first_name": "Ana", "last_name": "Pastora", "email": "p@x.org",
            "password": GOOD, "password_confirm": GOOD, "terms": "on",
        })
        stored = client.session["onboarding_admin"]
        assert "password" not in stored and GOOD not in str(stored)
        assert check_password(GOOD, stored["password_hash"])

    @pytest.mark.parametrize("password", ["corta1", "12345678", "password", "pastor@nueva.org"])
    def test_weak_passwords_are_refused(self, password):
        client = Client()
        response = walk(client, password=password)
        assert response.status_code == 200 and "alert-danger" in response.content.decode()
        assert not User.objects.filter(email="pastor@nueva.org").exists()

    def test_a_missing_password_is_an_error_not_a_crash(self):
        client = Client()
        client.post(reverse("onboarding_church"), {"name": "Iglesia X"})
        response = client.post(reverse("onboarding_admin"), {"first_name": "A", "last_name": "B", "email": "a@b.org", "terms": "on"})
        assert response.status_code == 200 and "obligatoria" in response.content.decode()

    def test_a_church_name_is_required(self):
        response = Client().post(reverse("onboarding_church"), {"name": "  "})
        assert response.status_code == 200 and "obligatorio" in response.content.decode()

    def test_the_e_mail_is_compared_ignoring_case(self, admin_user):
        client = Client()
        response = walk(client, email=admin_user.email.upper())
        assert "Ya existe una cuenta" in response.content.decode()

    def test_same_local_part_twice_does_not_crash(self, admin_user):
        local = admin_user.email.split("@")[0]
        response = walk(Client(), name="Otra Iglesia", email=f"{local}@distinto.org")
        assert response.status_code == 302
        assert User.objects.filter(email=f"{local}@distinto.org").exists()

    def test_odd_names_get_a_usable_reserved_free_subdomain(self):
        walk(Client(), name="日本語", email="uno@x.org")
        walk(Client(), name="www", email="dos@x.org")
        subdomains = set(Tenant.objects.filter(name__in=["日本語", "www"]).values_list("subdomain", flat=True))
        assert "" not in subdomains and "www" not in subdomains and len(subdomains) == 2

    def test_bad_currency_and_date_format_fall_back(self):
        walk(Client(), name="Con Valores Raros", email="raro@x.org", date_format="<script>", currency="XXX")
        tenant = Tenant.objects.get(name="Con Valores Raros")
        assert tenant.currency == "USD" and tenant.date_format == "DD/MM/YYYY"


@pytest.mark.django_db
class TestLimits:
    def test_a_connection_can_create_only_a_few_churches_per_hour(self, settings):
        settings.ONBOARDING_MAX_PER_HOUR = 2
        for number in range(2):
            assert walk(Client(), name=f"Iglesia {number}", email=f"u{number}@x.org").status_code == 302
        blocked = walk(Client(), name="Iglesia 3", email="u3@x.org")
        assert blocked.status_code == 429 and "demasiadas iglesias" in blocked.content.decode().lower()
        assert not Tenant.objects.filter(name="Iglesia 3").exists()

    def test_another_connection_is_not_affected(self, settings):
        settings.ONBOARDING_MAX_PER_HOUR = 1
        walk(Client(), name="Una", email="una@x.org", )
        other = Client()
        other.defaults["REMOTE_ADDR"] = "203.0.113.50"
        assert walk(other, name="Otra", email="otra@x.org").status_code == 302


@pytest.mark.django_db
class TestClosing:
    def test_it_can_be_closed(self, settings):
        settings.ALLOW_PUBLIC_SIGNUP = False
        client = Client()
        for name in ("onboarding_start", "onboarding_church", "onboarding_admin", "onboarding_settings"):
            response = client.get(reverse(name))
            assert response.status_code == 302 and response.url == reverse("login"), name
        assert client.get(reverse("account_signup")).status_code in (302, 200)
        assert Tenant.objects.count() == 0

    def test_a_single_church_install_closes_once_it_has_its_church(self, settings, admin_user):
        settings.SINGLE_CHURCH_INSTALL = True
        response = Client().get(reverse("onboarding_church"))
        assert response.status_code == 302 and response.url == reverse("login")

    def test_a_single_church_install_without_a_church_can_still_run_the_wizard(self, settings):
        settings.SINGLE_CHURCH_INSTALL = True
        assert Client().get(reverse("onboarding_church")).status_code == 200

    def test_the_allauth_signup_page_follows_the_same_switch(self, settings):
        settings.ALLOW_PUBLIC_SIGNUP = False
        response = Client().post(reverse("account_signup"), {"email": "x@y.org", "password1": GOOD, "password2": GOOD})
        assert not User.objects.filter(email="x@y.org").exists()
