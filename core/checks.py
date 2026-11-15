"""System checks (shown by `manage.py check` and at every start)."""

from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=False)
def host_header_links(app_configs, **kwargs):
    if "*" in settings.ALLOWED_HOSTS and not settings.SITE_URL and not settings.DEBUG:
        return [
            Warning(
                "ALLOWED_HOSTS accepts any host and SITE_URL is empty.",
                hint="Password-reset and invitation e-mails build their links from the request's "
                "Host header, which an attacker can forge. Set SITE_URL (and preferably ALLOWED_HOSTS) "
                "to your public address.",
                id="core.W001",
            )
        ]
    return []
