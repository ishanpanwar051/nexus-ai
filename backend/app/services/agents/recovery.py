"""Failure recovery, timeout enforcement, exponential backoff retries, and graceful fallbacks."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple, TypeVar

import httpx

from app.core.exceptions import NexusException
from app.core.logging import logger

T = TypeVar("T")

RETRYABLE_EXCEPTIONS = (
    asyncio.TimeoutError,
    TimeoutError,
    httpx.TimeoutException,
    httpx.TransportError,
    ConnectionError,
    OSError,
)


@dataclass
class RetryPolicy:
    """Bounded exponential backoff policy for agent nodes and external tool calls."""

    max_retries: int = 2
    base_delay_seconds: float = 0.15
    max_delay_seconds: float = 2.0
    timeout_seconds: float = 20.0

    def delay_for_attempt(self, attempt: int) -> float:
        return min(self.max_delay_seconds, self.base_delay_seconds * (2 ** max(0, attempt)))


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, NexusException):
        return exc.status_code in (429, 502, 503, 504)
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response is not None and exc.response.status_code in (429, 500, 502, 503, 504)
    return isinstance(exc, RETRYABLE_EXCEPTIONS)


class FailureRecoveryExecutor:
    """Executes async agent operations with timeout bounds, retry backoff, and safe fallback."""

    def __init__(self, default_policy: Optional[RetryPolicy] = None) -> None:
        self.default_policy = default_policy or RetryPolicy()

    async def execute(
        self,
        operation_name: str,
        fn: Callable[[], Awaitable[Dict[str, Any]]],
        fallback_response: Optional[str] = None,
        policy: Optional[RetryPolicy] = None,
    ) -> Tuple[Dict[str, Any], int, Optional[str]]:
        """Run an agent step cleanly. Returns (result_dict, retry_count, error_message_if_fallback)."""
        cfg = policy or self.default_policy
        last_exc: Optional[Exception] = None
        retries_used = 0

        for attempt in range(cfg.max_retries + 1):
            try:
                result = await asyncio.wait_for(fn(), timeout=cfg.timeout_seconds)
                return result, retries_used, None
            except Exception as exc:
                last_exc = exc
                if attempt < cfg.max_retries and _is_retryable(exc):
                    retries_used += 1
                    delay = cfg.delay_for_attempt(attempt)
                    logger.warning(
                        "Agent operation transient failure; retrying.",
                        operation=operation_name,
                        attempt=attempt + 1,
                        delay_seconds=delay,
                        error=str(exc),
                    )
                    await asyncio.sleep(delay)
                    continue
                break

        err_msg = f"{type(last_exc).__name__}: {str(last_exc)[:200]}" if last_exc else "Unknown failure"
        logger.error(
            "Agent operation exhausted retries; returning graceful fallback.",
            operation=operation_name,
            retries=retries_used,
            error=err_msg,
        )
        msg = fallback_response or (
            "I encountered a temporary service interruption while checking that information. "
            "I am escalating this conversation to our support team so a specialist can help you right away."
        )
        return (
            {
                "final_response": msg,
                "confidence_score": 0.35,
                "retrieved_context": "",
                "citations": [],
                "escalated": True,
                "escalation_reason": f"Graceful fallback after {retries_used} retries in {operation_name} ({err_msg}).",
            },
            retries_used,
            err_msg,
        )


failure_recovery = FailureRecoveryExecutor()
