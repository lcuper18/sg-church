"""
Links in e-mails never follow a forged Host header, the system warns when that cannot be
guaranteed, and the Django admin sits behind the normal sign-in.
"""

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client, RequestFactory
from django.urls import reverse

from core.adapters import anchor_to_site_url
from emails import notify

EVIL = "evil.example.net"
HOME = "https://iglesia.example.org"


@pytest.fixture(autouse=True)
def any_host(settings):
    settings.ALLOWED_HOSTS = ["*"]


@pytest.mark.django_db
class TestHostHeader:
    def test_the_reset_e_mail_links_to_our_site_not_the_forged_host(self, settings, admin_user):
        settings.SITE_URL = HOME
        Client().post(reverse("account_reset_password"), {"email": admin_user.email}, HTTP_HOST=EVIL)
        links = [line for line in mail.outbox[0].body.splitlines() if "http" in line]
        assert links and all(link.startswith(HOME) and EVIL not in link for link in links)
        assert "/accounts/password/reset/key/" in links[0]

    def test_our_own_e_mails_ignore_the_request_host(self, settings):
        settings.SITE_URL = HOME
        request = RequestFactory().get("/", HTTP_HOST=EVIL)
        assert notify._site_url(request) == HOME

    def test_the_admin_generated_reset_link_uses_it_too(self, settings, authenticated_client, admin_user):
        from django.contrib.auth import get_user_model

        settings.SITE_URL = HOME
        target = get_user_model().objects.create_user(
            email="otro@iglesia.org", password="Clave-Segura-2026", role="pastor", tenant=admin_user.tenant
        )
        response = authenticated_client.post(reverse("user_reset_link", args=[target.pk]), HTTP_HOST=EVIL)
        assert f'value="{HOME}/accounts/password/reset/key/' in response.content.decode()

    def test_without_a_site_url_nothing_changes(self, settings):
        settings.SITE_URL = ""
        assert anchor_to_site_url("http://x.org/a/b/?q=1") == "http://x.org/a/b/?q=1"

    def test_anchoring_keeps_path_and_query(self, settings):
        settings.SITE_URL = HOME + "/"
        assert anchor_to_site_url("http://evil/a/b/?q=1") == f"{HOME}/a/b/?q=1"


class TestSystemCheck:
    def test_warns_when_any_host_is_accepted_and_there_is_no_site_url(self, settings):
        from core.checks import host_header_links

        settings.DEBUG = False
        settings.SITE_URL = ""
        assert [w.id for w in host_header_links(None)] == ["core.W001"]

    def test_quiet_when_site_url_is_set_or_hosts_are_explicit(self, settings):
        from core.checks import host_header_links

        settings.DEBUG = False
        settings.SITE_URL = HOME
        assert host_header_links(None) == []
        settings.SITE_URL = ""
        settings.ALLOWED_HOSTS = ["iglesia.example.org"]
        assert host_header_links(None) == []


@pytest.mark.django_db
class TestAdminLogin:
    def test_anonymous_visitors_are_sent_to_the_normal_sign_in(self):
        response = Client().get("/admin/login/")
        assert response.status_code == 302 and response.url.startswith(reverse("login"))
        assert "next=" in response.url

    def test_the_admin_index_also_goes_through_it(self):
        response = Client().get("/admin/", follow=True)
        assert response.redirect_chain[-1][0].startswith(reverse("login"))

    def test_a_superuser_still_gets_in(self, db):
        from django.contrib.auth import get_user_model

        boss = get_user_model().objects.create_superuser(email="root@x.org", password="Clave-Segura-2026")
        client = Client()
        client.force_login(boss)
        assert client.get("/admin/").status_code == 200

    def test_the_address_can_be_changed(self):
        from django.conf import settings

        assert settings.ADMIN_URL.endswith("/")
