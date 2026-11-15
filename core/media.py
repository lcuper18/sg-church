"""Serving uploaded files (photos, receipts, logos) with permission checks.

Nothing under MEDIA_ROOT is public except church logos (they appear on the public donation page).
A photo needs a signed-in user of the same church who manages members; a receipt, one who manages
finance. Files stored before the paths carried the church id are resolved through the database."""

import mimetypes
import re

from django.conf import settings
from django.http import FileResponse, Http404
from django.utils._os import safe_join
from django.views.decorators.http import require_GET

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
KINDS = (
    ("members/photos", "photo"),
    ("expenses/receipts", "receipt"),
    ("church_logos", "logo"),
)


def _owner(name):
    """(kind, church id) of a stored file, from its path or, for old files, from the database."""
    for prefix, kind in KINDS:
        match = re.fullmatch(rf"{re.escape(prefix)}/({UUID})/[^/]+", name)
        if match:
            return kind, match.group(1)
    # Legacy layout: <kind>/<original file name>
    from finance.models import Expense
    from members.models import Member
    from tenants.models import Tenant

    for kind, model, field in (("photo", Member, "photo"), ("receipt", Expense, "receipt")):
        row = model.all_objects.filter(**{field: name}).first()
        if row:
            return kind, str(row.tenant_id)
    tenant = Tenant.objects.filter(logo=name).first()
    if tenant:
        return "logo", str(tenant.pk)
    return None, None


def _allowed(user, kind, tenant_id):
    if kind == "logo":
        return True
    if not user.is_authenticated or str(user.tenant_id) != tenant_id:
        return False
    return user.can_manage_members if kind == "photo" else user.can_manage_finance


@require_GET
def serve_media(request, name):
    kind, tenant_id = _owner(name)
    if kind is None or not _allowed(request.user, kind, tenant_id):
        raise Http404  # the same answer for "no such file" and "not yours": nothing to probe
    try:
        path = safe_join(settings.MEDIA_ROOT, name)
        handle = open(path, "rb")
    except (ValueError, OSError):
        raise Http404
    content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
    response = FileResponse(handle, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox; default-src 'none'; img-src 'self'"
    response["Cache-Control"] = "public, max-age=3600" if kind == "logo" else "private, max-age=300"
    return response
