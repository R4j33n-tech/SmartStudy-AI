"""Small SMTP helper for transactional account email."""
import smtplib
import ssl
from email.message import EmailMessage


def email_is_configured(config) -> bool:
    return bool(config.get("MAIL_SERVER") and config.get("MAIL_FROM"))


def send_password_reset_email(config, recipient: str, token: str) -> None:
    message = EmailMessage()
    message["Subject"] = "Your SmartStudy AI password reset token"
    message["From"] = config["MAIL_FROM"]
    message["To"] = recipient
    message.set_content(
        "A password reset was requested for your SmartStudy AI account.\n\n"
        f"Reset token: {token}\n\n"
        "Enter this token in the Reset Password form within 30 minutes. "
        "If you did not request this, you can ignore this email."
    )

    timeout = 10
    if config.get("MAIL_USE_SSL"):
        with smtplib.SMTP_SSL(
            config["MAIL_SERVER"], config["MAIL_PORT"],
            timeout=timeout, context=ssl.create_default_context(),
        ) as smtp:
            _send(smtp, config, message)
    else:
        with smtplib.SMTP(config["MAIL_SERVER"], config["MAIL_PORT"], timeout=timeout) as smtp:
            if config.get("MAIL_USE_TLS", True):
                smtp.starttls(context=ssl.create_default_context())
            _send(smtp, config, message)


def _send(smtp, config, message: EmailMessage) -> None:
    username = config.get("MAIL_USERNAME")
    if username:
        smtp.login(username, config.get("MAIL_PASSWORD", ""))
    smtp.send_message(message)
