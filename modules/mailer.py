"""Sends (or, by default, only previews) e-mails.

MAIL_MODE=preview (the default): the message is written to instance/mail_preview/ and nothing leaves this
computer. The delivery record says "previewed", never "sent".
MAIL_MODE=smtp: the message is handed to the SMTP server named in the environment. Credentials are never logged.
"""
import hashlib
import html as htmllib
import logging
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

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


_YELLOW, _YELLOW_DARK, _SOFT, _INK, _MUTED, _LINE = "#facc15", "#eab308", "#fff9e5", "#141414", "#525252", "#e5e5e5"


def _branded_html(lang: str, subject: str, lines: list, button_label: str, link: str, T) -> str:
    """Table-based HTML that survives Gmail and phones: black banner with a yellow rule, soft-yellow page, one clear button, plain link below. Yellow, black and white."""
    esc = lambda x: htmllib.escape(str(x), quote=True)          # noqa: E731
    font = ("'Noto Sans Tamil','Noto Sans Devanagari','Noto Sans Telugu','Segoe UI',Helvetica,Arial,sans-serif")
    body = []
    for line in lines:
        if line.startswith("http"):
            if line != link:                                      # e.g. the unsubscribe link of the Day-7 reminder
                body.append(f'<p style="margin:0 0 14px;font-size:14px;word-break:break-all"><a href="{esc(line)}" style="color:{_INK};text-decoration:underline">{esc(line)}</a></p>')
            continue                                              # the main link is the button and a plain link below
        body.append(f'<p style="margin:0 0 14px;font-size:16px;line-height:1.7;color:{_INK}">{esc(line)}</p>')
    action = ""
    if link:
        action = (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:22px 0"><tr>'
                  f'<td style="background:{_YELLOW};border:1px solid {_YELLOW_DARK};border-radius:8px"><a href="{esc(link)}" style="display:inline-block;'
                  f'padding:13px 26px;font-size:16px;font-weight:700;color:{_INK};text-decoration:none">{esc(button_label)}</a>'
                  f'</td></tr></table>'
                  f'<p style="margin:0 0 6px;font-size:13px;line-height:1.6;color:{_MUTED}">{esc(T("If the button does not work, copy this link into your browser:"))}</p>'
                  f'<p style="margin:0;font-size:13px;line-height:1.6;word-break:break-all"><a href="{esc(link)}" style="color:{_INK};text-decoration:underline">{esc(link)}</a></p>')
    footer = esc(T("Awareness and general wellness only. Not a medical diagnosis."))
    return (f'<!doctype html><html lang="{esc(lang)}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(subject)}</title></head>'
            f'<body style="margin:0;padding:0;background:{_SOFT};font-family:{font}">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{_SOFT}"><tr><td align="center" style="padding:24px 12px">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:12px;overflow:hidden;border:1px solid {_LINE}">'
            f'<tr><td style="background:{_INK};border-bottom:4px solid {_YELLOW};padding:22px 28px"><span style="font-size:22px;font-weight:700;color:#ffffff;letter-spacing:.2px">FaceSkin <span style="color:{_YELLOW}">AI</span></span><br>'
            f'<span style="font-size:13px;color:#d4d4d4">{esc(T("Analyse Your Skin. Personalize Your Wellness."))}</span></td></tr>'
            f'<tr><td style="padding:28px">{"".join(body)}{action}</td></tr>'
            f'<tr><td style="padding:16px 28px;background:#ffffff;border-top:1px solid {_LINE};font-size:12px;line-height:1.6;color:{_MUTED}">{footer}</td></tr>'
            f'</table></td></tr></table></body></html>')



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
    button = {"verify": ("Confirm e-mail address", v.get("link")), "reset": ("Choose a new password", v.get("link")),
              "day7": ("Open my dashboard", v.get("link"))}[kind]
    html = _branded_html(lang, subject, lines, T(button[0]), button[1], T)
    return subject, text, html


def _long(path: Path) -> Path:
    """Windows stops at 260 characters; this project folder is deep, so use the extended-length form."""
    if os.name == "nt":
        absolute = str(path.resolve())
        if not absolute.startswith("\\\\?\\"):
            return Path("\\\\?\\" + absolute)
    return path


def _fail(record, error) -> None:
    """Keep a clear record of a failed message (no address, no secret), then tell the caller."""
    record.status = "failed"
    record.error = (type(error).__name__ + ": " + re.sub(r"\S*@\S*", "<address>", str(error)))[:290]
    db.session.add(record)
    db.session.commit()
    log.warning("E-mail '%s' failed: %s", record.kind, record.error)
    raise MailError(record.error) from None


def send(kind: str, to: str, user_id: int, lang: str, job_id=None, **values) -> EmailDeliveryRecord:
    """Deliver or preview one message and record what happened. Raises MailError if it could not be done.

    Whatever goes wrong (template, SMTP, or writing the preview file) is recorded as a failed message and raised as
    MailError, so the website can show a clear message instead of an error page."""
    record = EmailDeliveryRecord(user_id=user_id, job_id=job_id, kind=kind, subject=kind, mode=mode(), status="previewed")
    try:
        subject, text, html = render(kind, lang, **values)
        record.subject = subject[:200]
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, config.MAIL_FROM, to
        msg["Date"], msg["Message-ID"] = formatdate(localtime=False), make_msgid(domain="faceskin.local")
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
    except Exception as error:
        _fail(record, error)
    if mode() == "preview":
        try:
            folder = _long(config.MAIL_PREVIEW_DIR)
            folder.mkdir(parents=True, exist_ok=True)
            tag = hashlib.sha1(to.lower().encode()).hexdigest()[:6]
            stem = f"{clock.utcnow():%m%d-%H%M%S%f}_{kind}_{tag}"
            (folder / f"{stem}.eml").write_bytes(bytes(msg))
            (folder / f"{stem}.html").write_text(html, encoding="utf-8")
        except OSError as error:
            _fail(record, error)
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
    except Exception as error:                          # never include credentials in the message
        _fail(record, error)
    record.status = "sent"
    db.session.add(record)
    db.session.commit()
    return record


def status() -> dict:
    """What the mail settings are, without any secret (for `flask email-status`)."""
    return {"mode": mode(), "MAIL_MODE": config.MAIL_MODE, "SMTP_HOST": config.SMTP_HOST or "(not set)",
            "SMTP_PORT": config.SMTP_PORT, "TLS": config.SMTP_USE_TLS,
            "SMTP_USERNAME set": bool(config.SMTP_USERNAME), "SMTP_PASSWORD set": bool(config.SMTP_PASSWORD),
            "MAIL_FROM": config.MAIL_FROM}


def send_day7_test(to: str, lang: str = "en") -> str:
    """Send ONE real Day-7 reminder (the real template) as a clearly marked test. Touches no plan, job or user date.

    Only `flask send-day7-test --confirm` calls this. It refuses in preview mode. Returns the subject sent."""
    if not smtp_ready():
        raise MailError("MAIL_MODE is not 'smtp' or SMTP_HOST/MAIL_FROM is empty, so nothing was sent.")
    subject, text, html = render("day7", lang, name="there", link=f"{config.APP_BASE_URL}/account",
                                 unsubscribe=f"{config.APP_BASE_URL}/account/profile")
    subject = "[TEST] " + subject
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, config.MAIL_FROM, to
    msg["Date"], msg["Message-ID"] = formatdate(localtime=False), make_msgid(domain="faceskin.local")
    msg.set_content("This is a test of the Day-7 reminder. No plan was changed.\n\n" + text)
    msg.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
            if config.SMTP_USE_TLS:
                server.starttls(context=ssl.create_default_context())
            if config.SMTP_USERNAME:
                server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            server.send_message(msg)
    except Exception as error:
        raise MailError(type(error).__name__ + ": " + re.sub(r"\S*@\S*", "<address>", str(error))[:200])
    return subject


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
