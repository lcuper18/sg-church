"""Where uploaded files are stored: `<kind>/<church id>/<random name>.<ext>`.

The random name means a file cannot be found by guessing ("factura.pdf"), and the church id in
the path lets `core.media.serve_media` decide who may open it without a database lookup. These are
module-level functions (not lambdas) because migrations refer to them by name."""

import os
import uuid


def _path(kind, tenant_id, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"{kind}/{tenant_id}/{uuid.uuid4().hex}{extension}"


def member_photo_path(instance, filename):
    return _path("members/photos", instance.tenant_id, filename)


def expense_receipt_path(instance, filename):
    return _path("expenses/receipts", instance.tenant_id, filename)


def church_logo_path(instance, filename):
    return _path("church_logos", instance.pk, filename)
