"""Who may create a church, and how often (see ALLOW_PUBLIC_SIGNUP in settings)."""

from django.conf import settings
from django.core.cache import cache

from core.adapters import AccountAdapter

WINDOW_SECONDS = 3600


def signup_open():
    """Is the public sign-up (onboarding wizard, allauth sign-up page) available?"""
    if not settings.ALLOW_PUBLIC_SIGNUP:
        return False
    if settings.SINGLE_CHURCH_INSTALL:
        from tenants.models import Tenant

        return not Tenant.objects.exists()  # the one church is created once
    return True


def _key(request):
    return f"onboarding:created:{AccountAdapter().get_client_ip(request)}"


def over_limit(request):
    return cache.get(_key(request), 0) >= settings.ONBOARDING_MAX_PER_HOUR


def count_creation(request):
    key = _key(request)
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, WINDOW_SECONDS)
