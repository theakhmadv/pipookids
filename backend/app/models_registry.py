"""Alembic autogenerate uchun barcha modellarni bitta joyda import qiladi."""

from app.modules.attendance.models import Attendance  # noqa: F401
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.children.models import Child, Group, ParentChild  # noqa: F401
from app.modules.health.models import HealthCheck  # noqa: F401
from app.modules.invoices.models import Invoice, InvoiceReminder, Payment  # noqa: F401
from app.modules.messages.models import Message  # noqa: F401
from app.modules.nodavlat.models import NodavlatVisit  # noqa: F401
from app.modules.tenants.models import Tenant  # noqa: F401
from app.modules.users.models import User  # noqa: F401
