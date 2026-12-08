import re
from typing import List, Tuple
from app.schemas.security import PiiEntity


class PiiScrubber:
    """Enterprise PII detector and scrubber adhering to PCI-DSS and GDPR privacy standards."""

    CREDIT_CARD_REGEX = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
    SSN_REGEX = re.compile(r"\b\d{3}[- ]?\d{2}[- ]?\d{4}\b")
    EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
    PHONE_REGEX = re.compile(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b")

    @staticmethod
    def luhn_checksum(card_number: str) -> bool:
        """Verify credit card number validity using Luhn algorithm."""
        digits = [int(c) for c in card_number if c.isdigit()]
        if len(digits) < 13 or len(digits) > 19:
            return False
        total = 0
        reverse_digits = digits[::-1]
        for i, d in enumerate(reverse_digits):
            if i % 2 == 1:
                doubled = d * 2
                total += doubled - 9 if doubled > 9 else doubled
            else:
                total += d
        return total % 10 == 0

    def scan_and_redact(self, text: str) -> Tuple[str, List[PiiEntity]]:
        pii_entities: List[PiiEntity] = []
        redacted = text

        # 1. Credit Card Check (with Luhn validation)
        for match in self.CREDIT_CARD_REGEX.finditer(text):
            candidate = match.group(0)
            clean_digits = "".join(c for c in candidate if c.isdigit())
            if self.luhn_checksum(clean_digits):
                last4 = clean_digits[-4:]
                masked = f"[CARD_REDACTED_****{last4}]"
                redacted = redacted.replace(candidate, masked)
                pii_entities.append(
                    PiiEntity(
                        entity_type="CREDIT_CARD",
                        start=match.start(),
                        end=match.end(),
                        text_snippet=f"****{last4}",
                    )
                )

        # 2. SSN Check
        for match in self.SSN_REGEX.finditer(text):
            candidate = match.group(0)
            masked = "[SSN_REDACTED]"
            redacted = redacted.replace(candidate, masked)
            pii_entities.append(
                PiiEntity(
                    entity_type="SSN",
                    start=match.start(),
                    end=match.end(),
                    text_snippet="***-**-****",
                )
            )

        return redacted, pii_entities

    def redact_sensitive_for_logs(self, text: str) -> str:
        """Redact cards, SSNs, email addresses, and phone numbers before writing security or audit logs."""
        if not text:
            return text
        redacted, _ = self.scan_and_redact(text)
        redacted = self.EMAIL_REGEX.sub("[EMAIL_REDACTED]", redacted)
        redacted = self.PHONE_REGEX.sub("[PHONE_REDACTED]", redacted)
        return redacted


pii_scrubber = PiiScrubber()
