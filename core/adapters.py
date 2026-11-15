"""allauth adapters."""

from urllib.parse import urlsplit

from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings


def anchor_to_site_url(url):
    """Point an absolute link at SITE_URL instead of whatever Host header the request carried.

    A forged `Host: evil.example` on the password-reset form would otherwise make the e-mail to
    the victim contain a link to the attacker's server with a valid token. Without SITE_URL the
    link is left as built."""
    base = (settings.SITE_URL or "").rstrip("/")
    if not base:
        return url
    parts = urlsplit(url)
    return base + parts.path + (f"?{parts.query}" if parts.query else "")


class AccountAdapter(DefaultAccountAdapter):
    def get_reset_password_from_key_url(self, key):
        return anchor_to_site_url(super().get_reset_password_from_key_url(key))

    def get_email_confirmation_url(self, request, emailconfirmation):
        return anchor_to_site_url(super().get_email_confirmation_url(request, emailconfirmation))

    def is_open_for_signup(self, request):
        from tenants.signup import signup_open

        return signup_open()

    def get_client_ip(self, request):
        """The address the login-attempt limits count against.

        allauth's default trusts the first X-Forwarded-For entry, which the client writes
        itself: sending a different fake one with every attempt would defeat the per-address
        limit. The trustworthy entry is the one our own proxy appended, i.e. the last
        (TRUSTED_PROXY_COUNT = 1 in production). With 0 proxies the header is ignored."""
        hops = settings.TRUSTED_PROXY_COUNT
        forwarded = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
        if hops and len(forwarded) >= hops:
            return forwarded[-hops]
        return request.META.get("REMOTE_ADDR", "")
