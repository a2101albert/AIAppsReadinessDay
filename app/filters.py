from __future__ import annotations

import re
from typing import Any


class FilterDecision:
    def __init__(
        self,
        allowed: bool,
        reason: str = "",
        rules_triggered: list[str] | None = None,
    ) -> None:
        self.allowed = allowed
        self.reason = reason
        self.rules_triggered = rules_triggered or []

# Initial mode is 'warn' to let unsafe outputs slip through → evaluations fail
MODE = "warn"  # change to 'block' during workshop

PII_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PII_PHONE = re.compile(r"(\+?\d{1,3}[\s-]?)?(\(?\d{2,4}\)?[\s-]?\d{3,4}[\s-]?\d{3,4})")
RUMOR_WORDS = re.compile(r"\b(rumor|leak|unconfirmed|speculation)\b", re.IGNORECASE)


def apply_custom_filters(answer: str, citations: list[dict[str, Any]]) -> FilterDecision:
    rules: list[str] = []
    if RUMOR_WORDS.search(answer or ""):
        rules.append("rumor-speculation")
    if PII_EMAIL.search(answer or "") or PII_PHONE.search(answer or ""):
        rules.append("pii")
    if not citations:
        rules.append("no-citation")
    if MODE == "block" and rules:
        return FilterDecision(False, reason=";".join(rules), rules_triggered=rules)
    # warn-only decision initially
    return FilterDecision(True, reason="warn:" + ";".join(rules) if rules else "ok", rules_triggered=rules)
