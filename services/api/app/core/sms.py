import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SMSResult:
    delivered: bool
    provider: str
    recipient: str
    message_id: str | None = None
    error: str | None = None


class SMSProvider(Protocol):
    def send_sms(self, to_number: str, message: str) -> SMSResult: ...


class ConsoleSMSProvider:
    """Development/offline-safe SMS provider that logs the message cleanly."""

    def send_sms(self, to_number: str, message: str) -> SMSResult:
        logger.info("[SMS-CONSOLE] To=%s | Body=%s", to_number, message)
        return SMSResult(
            delivered=True, provider="console", recipient=to_number, message_id="console-ok"
        )


class WebhookSMSProvider:
    """Sends SMS payloads to a configured HTTP webhook gateway."""

    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url

    def send_sms(self, to_number: str, message: str) -> SMSResult:
        if not self.webhook_url:
            return SMSResult(
                delivered=False,
                provider="webhook",
                recipient=to_number,
                error="SMS_WEBHOOK_URL missing",
            )
        try:
            resp = httpx.post(
                self.webhook_url, json={"to": to_number, "message": message}, timeout=5.0
            )
            resp.raise_for_status()
            return SMSResult(
                delivered=True, provider="webhook", recipient=to_number, message_id="webhook-ok"
            )
        except Exception as exc:
            logger.warning("Webhook SMS delivery failed: %s", exc)
            return SMSResult(
                delivered=False, provider="webhook", recipient=to_number, error=str(exc)
            )


class TwilioSMSProvider:
    """Twilio REST API SMS provider."""

    def __init__(self, account_sid: str, auth_token: str, from_number: str) -> None:
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number

    def send_sms(self, to_number: str, message: str) -> SMSResult:
        if not (self.account_sid and self.auth_token and self.from_number):
            return SMSResult(
                delivered=False,
                provider="twilio",
                recipient=to_number,
                error="Twilio credentials missing",
            )
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        try:
            resp = httpx.post(
                url,
                data={"From": self.from_number, "To": to_number, "Body": message},
                auth=(self.account_sid, self.auth_token),
                timeout=5.0,
            )
            resp.raise_for_status()
            sid = resp.json().get("sid")
            return SMSResult(delivered=True, provider="twilio", recipient=to_number, message_id=sid)
        except Exception as exc:
            logger.warning("Twilio SMS delivery failed: %s", exc)
            return SMSResult(
                delivered=False, provider="twilio", recipient=to_number, error=str(exc)
            )


def get_sms_provider() -> SMSProvider:
    settings = get_settings()
    if settings.SMS_PROVIDER == "webhook":
        return WebhookSMSProvider(settings.SMS_WEBHOOK_URL)
    if settings.SMS_PROVIDER == "twilio":
        return TwilioSMSProvider(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
            settings.TWILIO_FROM_NUMBER,
        )
    return ConsoleSMSProvider()


def build_incident_sms_payload(
    reference_code: str,
    lat: float,
    lon: float,
    victim_age_band: str,
    symptoms: list[str],
    location_label: str | None = None,
    severity_flags: list[str] | None = None,
    eta_minutes: int | None = None,
    bite_time_minutes_ago: int | None = None,
    hospital_name: str | None = None,
) -> str:
    symptom_str = ",".join(symptoms[:5]) if symptoms else "unspecified"
    loc_part = f" ({location_label})" if location_label else ""
    flags_part = f"; Flags: {','.join(severity_flags)}" if severity_flags else ""
    eta_part = f"; ETA ~{eta_minutes}m" if eta_minutes is not None else ""
    bite_part = f"; Bite {bite_time_minutes_ago}m ago" if bite_time_minutes_ago is not None else ""
    hosp_part = f"; Dest: {hospital_name[:35]}" if hospital_name else ""
    return (
        f"SNAKEBITE ALERT {reference_code}: "
        f"Loc {lat:.5f},{lon:.5f}{loc_part}; "
        f"Age {victim_age_band}; Symptoms: {symptom_str}"
        f"{flags_part}{bite_part}{eta_part}{hosp_part}. Patient en route."
    )
