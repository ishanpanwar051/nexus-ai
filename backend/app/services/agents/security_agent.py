import re
from typing import List, Tuple

from app.services.llm.llm_client import llm_client
from app.services.security.injection_detector import injection_detector
from app.services.security.pii_scrubber import pii_scrubber


class SecurityValidationAgent:
    """Agent responsible for unified multi-layer security inspection, PII scrubbing, and grounding checks."""

    MAX_QUERY_LENGTH = 4000

    @classmethod
    def scan_input(cls, text: str) -> Tuple[bool, List[str]]:
        """Detect prompt injection, jailbreaks, SQL/XSS payloads, and length limits."""
        scan_result = injection_detector.scan(text)
        violations = list(scan_result.violations)

        if len(text) > cls.MAX_QUERY_LENGTH:
            violations.append(f"Payload length exceeds {cls.MAX_QUERY_LENGTH:,} characters limit.")

        return len(violations) == 0, violations

    @staticmethod
    def redact_pii(text: str) -> str:
        """Scrub Luhn-validated payment cards and SSNs before model calls or output."""
        if not text:
            return text
        sanitized, _ = pii_scrubber.scan_and_redact(text)
        return sanitized

    @classmethod
    def validate_output(
        cls,
        output_text: str,
        retrieved_context: str,
        confidence_threshold: float = 0.50,
    ) -> Tuple[bool, float, str]:
        """Deterministic grounding score checking overlap between answer and retrieved context."""
        if not retrieved_context:
            confidence = 0.40
        else:
            answer_words = set(re.findall(r"\b\w{4,}\b", output_text.lower()))
            context_words = set(re.findall(r"\b\w{4,}\b", retrieved_context.lower()))
            overlap = len(answer_words.intersection(context_words))
            grounding_ratio = overlap / max(1, len(answer_words))
            confidence = min(0.98, max(0.40, round(0.50 + (grounding_ratio * 0.45), 2)))

        is_grounded = confidence >= confidence_threshold
        return is_grounded, confidence, cls.redact_pii(output_text)

    @classmethod
    async def avalidate_output(
        cls,
        output_text: str,
        retrieved_context: str,
        confidence_threshold: float = 0.50,
    ) -> Tuple[bool, float, str]:
        """Use LLM-as-a-judge faithfulness verification when live LLM is active, else deterministic check."""
        redacted_output = cls.redact_pii(output_text)
        if retrieved_context and llm_client.is_live_enabled:
            verdict = await llm_client.evaluate_faithfulness(redacted_output, retrieved_context)
            if verdict is not None:
                is_grounded, llm_conf, _ = verdict
                return is_grounded and llm_conf >= confidence_threshold, llm_conf, redacted_output
        return cls.validate_output(redacted_output, retrieved_context, confidence_threshold)


security_agent = SecurityValidationAgent()
