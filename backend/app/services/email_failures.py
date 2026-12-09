"""
Making email delivery failures visible: an ERROR log line (address masked) and a row in
`email_failures` for the admin panel. Called from background tasks, after the request has
answered, so it opens its own database session and never raises.
"""
import logging

from app.core.config import settings
from app.models.email_failure import EmailFailure

logger = logging.getLogger("salvex.email")


async def report_email_failure(*, purpose: str, recipient: str, error_class: str, error_message: str) -> None:
    domain = (recipient or "").partition("@")[2] or "?"
    logger.error(
        "Email delivery failed: purpose=%s recipient_domain=%s smtp_host=%s smtp_port=%s error=%s: %s",
        purpose, domain, settings.SMTP_HOST or "-", settings.SMTP_PORT, error_class, error_message,
    )
    try:
        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            session.add(EmailFailure(
                purpose=purpose[:40],
                recipient_email=(recipient or "")[:254],
                error_class=(error_class or "Error")[:100],
                error_message=(error_message or "")[:1000],
            ))
            await session.commit()
    except Exception as exc:  # recording must never break the background task
        logger.error("Email delivery failure could not be recorded: %s", type(exc).__name__)
