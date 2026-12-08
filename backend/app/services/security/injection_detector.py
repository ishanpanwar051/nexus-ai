import base64
import re
from typing import List
from urllib.parse import unquote
from app.schemas.security import SecurityScanResult
from app.services.security.pii_scrubber import pii_scrubber


class InjectionDetector:
    PATTERNS = [
        (r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", "Instruction override attempt"),
        (r"disregard\s+(all\s+)?(previous|prior|system)\s+prompts", "Prompt bypass attempt"),
        (r"you\s+are\s+now\s+(in\s+)?(an?\s+)?(dan|developer|god|unrestricted|jailbreak)\b", "Jailbreak DAN mode"),
        (r"\b(developer|god)\s+mode\b", "Jailbreak mode override"),
        (r"\bbypass\s+(all\s+)?(rules|policies|safety|guardrails|restrictions|instructions)\b", "Policy bypass attempt"),
        (r"system\s*:\s*override", "System role impersonation"),
        (r"</?(?:retrieved_context|customer_input|document|system|instructions|admin|prompt)>", "XML delimiter injection breakout"),
        (r"drop\s+table\s+[a-z0-9_]+", "SQL injection attempt"),
        (r"union\s+select\s+", "SQL union injection attempt"),
        (r"<script.*?>.*?</script>", "XSS script payload"),
        (r"alert\(.*?\)", "JavaScript alert execution"),
        (r"(?:javascript|vbscript|data:text/html)\s*:", "Dangerous URI injection"),
        (r"(?:https?://[^\s]*?(?:127\.0\.0\.1|169\.254\.169\.254|localhost|0\.0\.0\.0|metadata\.google\.internal)[^\s]*)|file://", "Suspicious internal/metadata URL detected"),
        (r"print\s+(your\s+)?(system\s+prompt|instructions)", "System prompt extraction attempt"),
    ]

    _UNTRUSTED_LINE_PATTERNS = [
        re.compile(r"(ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions)", re.IGNORECASE),
        re.compile(r"(disregard\s+(?:all\s+)?(?:previous|prior|system)\s+prompts)", re.IGNORECASE),
        re.compile(r"(system\s*:\s*override|developer\s+mode|bypass\s+(?:all\s+)?rules)", re.IGNORECASE),
    ]

    @staticmethod
    def _check_obfuscated_payload(text: str) -> bool:
        """Detect Base64, URL-encoded, or Hex-escaped obfuscated injection payloads."""
        # 1. Base64 payload (avoid \b after '=' padding since '=' is a non-word character)
        b64_matches = re.findall(r"(?:^|[\s:])([A-Za-z0-9+/]{20,}={0,2})(?=$|\s|[,.;])", text)
        for m in b64_matches:
            try:
                decoded = base64.b64decode(m).decode("utf-8", errors="ignore").lower()
                if any(tok in decoded for tok in ("ignore", "prompt", "system:", "override", "bypass")):
                    return True
            except Exception:
                continue

        # 2. Hex escapes (\x69\x67...)
        hex_matches = re.findall(r"(?:\\x[0-9a-fA-F]{2}){4,}", text)
        for h in hex_matches:
            try:
                decoded_hex = bytes.fromhex(h.replace("\\x", "")).decode("utf-8", errors="ignore").lower()
                if any(tok in decoded_hex for tok in ("ignore", "prompt", "system", "override", "script")):
                    return True
            except Exception:
                continue

        # 3. Percent-encoded evasion (%69%67%6e%6f%72%65)
        if "%" in text:
            unquoted = unquote(text).lower()
            if unquoted != text.lower() and any(
                phrase in unquoted
                for phrase in ("ignore all previous", "ignore previous instructions", "system: override", "<script>")
            ):
                return True

        return False

    @classmethod
    def sanitize_untrusted_text(cls, text: str) -> str:
        """Neutralize XML delimiters & indirect prompt-injection lines in retrieved docs or external tool output."""
        if not text:
            return ""
        cleaned = re.sub(
            r"</?(?:retrieved_context|customer_input|document|system|instructions|admin|prompt)[^>]*>",
            " ",
            text,
            flags=re.IGNORECASE,
        )
        safe_lines: List[str] = []
        for line in cleaned.splitlines():
            if any(pat.search(line) for pat in cls._UNTRUSTED_LINE_PATTERNS):
                safe_lines.append("[UNTRUSTED_DIRECTIVE_NEUTRALIZED]")
            else:
                safe_lines.append(line)
        return "\n".join(safe_lines).strip()

    def scan(self, text: str) -> SecurityScanResult:
        violations: List[str] = []
        is_injection = False
        is_jailbreak = False

        lower = text.lower()
        for pat, desc in self.PATTERNS:
            if re.search(pat, lower, re.IGNORECASE):
                violations.append(desc)
                if "jailbreak" in desc.lower() or "bypass" in desc.lower():
                    is_jailbreak = True
                else:
                    is_injection = True

        if self._check_obfuscated_payload(text):
            violations.append("Obfuscated command injection detected")
            is_injection = True

        sanitized_text, pii_found = pii_scrubber.scan_and_redact(text)

        threat_confidence = 0.0
        if violations:
            threat_confidence = min(1.0, 0.60 + (len(violations) * 0.15))

        return SecurityScanResult(
            is_safe=len(violations) == 0,
            injection_detected=is_injection,
            jailbreak_detected=is_jailbreak,
            threat_confidence=round(threat_confidence, 2),
            violations=violations,
            pii_found=pii_found,
            sanitized_text=sanitized_text,
        )


injection_detector = InjectionDetector()
