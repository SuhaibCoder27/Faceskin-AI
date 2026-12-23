"""Sends (or, by default, only previews) e-mails.

MAIL_MODE=preview (the default): the message is written to instance/mail_preview/ and nothing leaves this
computer. The delivery record says "previewed", never "sent".
MAIL_MODE=smtp: the message is handed to the SMTP server named in the environment. Credentials are never logged.
"""
import logging
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import config
from extensions import db
from models import EmailDeliveryRecord
from modules import clock
from modules.i18n import translate

log = logging.getLogger("faceskin.mail")


def smtp_ready() -> bool:
    return config.MAIL_MODE == "smtp" and bool(config.SMTP_HOST and config.MAIL_FROM)


def mode() -> str:
    return "smtp" if smtp_ready() else "preview"


class MailError(Exception):
    pass


def render(kind: str, lang: str, **v) -> tuple:
    """Return (subject, plain text, html) for one of: verify, reset, day7."""
    T = lambda s, **kw: translate(s, lang, **kw)          # noqa: E731
    name = v.get("name", "")
    if kind == "verify":
        subject = T("Confirm your FaceSkin AI e-mail address")
        lines = [T("Hello {name},", name=name),
                 T("Thank you for creating a FaceSkin AI account. Please confirm this e-mail address using the link below. It works for {hours} hours.", hours=config.VERIFY_TOKEN_HOURS),
                 v["link"],
                 T("If you did not create an account, you can ignore this message.")]
    elif kind == "reset":
        subject = T("Reset your FaceSkin AI password")
        lines = [T("Hello {name},", name=name),
                 T("We received a request to reset your password. Use the link below within {minutes} minutes.", minutes=config.RESET_TOKEN_MINUTES),
                 v["link"],
                 T("If you did not ask for this, ignore this message. Your password stays the same.")]
    elif kind == "day7":
        subject = T("It's Day 7 — time to review your wellness plan!")
        lines = [T("Hello {name},", name=name),
                 T("Today is the last day of your seven-day wellness plan."),
                 T("Take a few minutes to see how the week went, tell us what to change in your preferences, and start your next plan when you are ready."),
                 T("Open your dashboard:"), v["link"],
                 T("This reminder was sent because you turned on plan reminders. You can change or turn it off here:"),
                 v["unsubscribe"]]
    else:
        raise ValueError(kind)
    text = "\n\n".join(lines)
    html_lines = []
    for line in lines:
        if line.startswith("http"):
            html_lines.append(f'<p><a href="{line}">{line}</a></p>')
        else:
            html_lines.append("<p>" + line.replace("&", "&amp;").replace("<", "&lt;") + "</p>")
    font = "'Noto Sans Tamil','Noto Sans Devanagari','Noto Sans Telugu',Segoe UI,Arial,sans-serif"
    html = (f'<!doctype html><html lang="{lang}"><body style="font-family:{font};color:#222C28;line-height:1.7;'
            f'max-width:34rem;margin:auto;padding:1rem">{"".join(html_lines)}</body></html>')
    return subject, text, html


def send(kind: str, to: str, user_id: int, lang: str, job_id=None, **values) -> EmailDeliveryRecord:
    """Deliver or preview one message and record what happened. Raises MailError if SMTP fails."""
    subject, text, html = render(kind, lang, **values)
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, config.MAIL_FROM, to
    msg["Date"], msg["Message-ID"] = formatdate(localtime=False), make_msgid(domain="faceskin.local")
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    record = EmailDeliveryRecord(user_id=user_id, job_id=job_id, kind=kind, subject=subject,
                                 mode=mode(), status="previewed")
    if mode() == "preview":
        config.MAIL_PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
        stamp = clock.utcnow().strftime("%Y%m%d-%H%M%S-%f")
        safe = re.sub(r"[^a-z0-9]+", "_", to.lower())
        (config.MAIL_PREVIEW_DIR / f"{stamp}_{kind}_{safe}.eml").write_bytes(bytes(msg))
        (config.MAIL_PREVIEW_DIR / f"{stamp}_{kind}_{safe}.html").write_text(html, encoding="utf-8")
        db.session.add(record)
        db.session.commit()
        log.info("Preview e-mail '%s' written (nothing was sent).", kind)
        return record
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
            if config.SMTP_USE_TLS:
                server.starttls(context=ssl.create_default_context())
            if config.SMTP_USERNAME:
                server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            server.send_message(msg)
        record.status = "sent"
    except Exception as error:                          # never include credentials in the message
        record.status = "failed"
        record.error = type(error).__name__ + ": " + re.sub(r"\S*@\S*", "<address>", str(error))[:200]
        db.session.add(record)
        db.session.commit()
        log.warning("E-mail '%s' failed: %s", kind, record.error)
        raise MailError(record.error)
    db.session.add(record)
    db.session.commit()
    return record


def status() -> dict:
    """What the mail settings are, without any secret (for `flask email-status`)."""
    return {"mode": mode(), "MAIL_MODE": config.MAIL_MODE, "SMTP_HOST": config.SMTP_HOST or "(not set)",
            "SMTP_PORT": config.SMTP_PORT, "TLS": config.SMTP_USE_TLS,
            "SMTP_USERNAME set": bool(config.SMTP_USERNAME), "SMTP_PASSWORD set": bool(config.SMTP_PASSWORD),
            "MAIL_FROM": config.MAIL_FROM}


def send_test(to: str) -> None:
    """Send one plain test message over SMTP. Only `flask send-test-email --confirm` calls this."""
    if not smtp_ready():
        raise MailError("MAIL_MODE is not 'smtp' or SMTP_HOST/MAIL_FROM is empty, so nothing was sent.")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "FaceSkin AI test e-mail", config.MAIL_FROM, to
    msg["Date"], msg["Message-ID"] = formatdate(localtime=False), make_msgid(domain="faceskin.local")
    msg.set_content("This is a test message from your FaceSkin AI installation. Mail delivery works. "
                    "You can ignore this message.")
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
            if config.SMTP_USE_TLS:
                server.starttls(context=ssl.create_default_context())
            if config.SMTP_USERNAME:
                server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            server.send_message(msg)
    except Exception as error:
        raise MailError(type(error).__name__ + ": " + re.sub(r"\S*@\S*", "<address>", str(error))[:200])
