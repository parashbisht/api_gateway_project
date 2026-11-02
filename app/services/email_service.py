"""Email notifications for clinic appointments.

Two backends are supported, selected via the EMAIL_BACKEND setting:

* `mock` (default): messages are written to the log and stored in
  `sent_messages`. Safe for local development and automated tests; no SMTP
  server is required.
* `smtp`: real delivery through an SMTP server using environment-configured
  credentials.

Notification failures are never allowed to corrupt a successful booking:
callers treat `send_*` as best-effort (see the appointment endpoints).
"""

import logging
import ssl
from email.message import EmailMessage

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger("clinic.email")

sent_messages: list[dict] = []


class EmailService:
    def __init__(self) -> None:
        self.backend = settings.EMAIL_BACKEND

    def send(
        self,
        to: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
    ) -> None:
        message = {
            "to": to,
            "subject": subject,
            "body_text": body_text,
            "body_html": body_html,
        }

        if self.backend == "smtp":
            self._send_smtp(to, subject, body_text, body_html)
        else:
            # Mock backend: record and log, no network required.
            sent_messages.append(message)
            logger.info(
                "Email (mock backend)",
                extra={
                    "to": to,
                    "subject": subject,
                    "backend": "mock",
                },
            )

    def _send_smtp(
        self,
        to: str,
        subject: str,
        body_text: str,
        body_html: str | None = None,
    ) -> None:
        import smtplib

        msg = EmailMessage()
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM}>"
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body_text)
        if body_html:
            msg.add_alternative(body_html, subtype="html")

        context = ssl.create_default_context()
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=settings.SMTP_TIMEOUT_SECONDS,
        ) as server:
            if settings.SMTP_USER:
                server.starttls(context=context)
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)

    def send_booking_confirmation(
        self,
        patient_email: str,
        patient_name: str,
        doctor_name: str,
        starts_at: str,
        ends_at: str,
    ) -> None:
        subject = "Your clinic appointment is confirmed"
        body_text = (
            f"Hi {patient_name},\n\n"
            f"Your appointment with Dr. {doctor_name} is confirmed.\n"
            f"Starts: {starts_at}\n"
            f"Ends:   {ends_at}\n\n"
            f"See you there.\n"
        )
        self.send(to=patient_email, subject=subject, body_text=body_text)

    def send_cancellation_notification(
        self,
        patient_email: str,
        patient_name: str,
        doctor_name: str,
        starts_at: str,
    ) -> None:
        subject = "Your clinic appointment was cancelled"
        body_text = (
            f"Hi {patient_name},\n\n"
            f"Your appointment with Dr. {doctor_name} on {starts_at} "
            f"has been cancelled.\n"
        )
        self.send(to=patient_email, subject=subject, body_text=body_text)


email_service = EmailService()
