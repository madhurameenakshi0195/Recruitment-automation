import logging

from app import db
from app.models import AuditLog

logger = logging.getLogger("recruitai.audit")


def audit(action, entity_type=None, entity_id=None, detail=None):
    """Write to the audit table and the log. Never raises (auditing must not break the request)."""
    logger.info("%s %s=%s %s", action, entity_type, entity_id, detail or "")
    try:
        db.session.add(AuditLog(action=action, entity_type=entity_type,
                                entity_id=entity_id, detail=(detail or "")[:2000]))
    except Exception:
        logger.exception("Could not write audit log")
