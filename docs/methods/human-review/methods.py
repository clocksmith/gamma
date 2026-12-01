"""Synthetic-testable components of the review-evidence audit."""
import hashlib
import re

REJECTION = re.compile(
    r"\b(?:not what i (?:asked|meant|wanted)|that's (?:wrong|not what)|"
    r"you (?:missed|ignored|misunderstood)|i (?:asked|said) (?:for|to|not to)|"
    r"(?:don't|do not) call (?:it|that) (?:done|complete)|"
    r"this (?:still )?(?:doesn't|does not) (?:work|meet))\b", re.I
)
DELIVERY = re.compile(
    r"\b(?:pushed|committed|landed|deployed|published|merged|verified)\b", re.I
)
EARLY_TOLERANCE_MS = 120_000
LATE_REPORT_MS = 3 * 24 * 60 * 60 * 1000
FOLLOW_UP_MS = 6 * 60 * 60 * 1000


def text_digest(text):
    normalized = " ".join(text.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def event_key(client, session, timestamp_ms, role, text):
    return client, session, timestamp_ms, role, text_digest(text)


def eligible_delay(report_ms, commit_ms):
    return -EARLY_TOLERANCE_MS <= report_ms - commit_ms <= LATE_REPORT_MS


def rejection_flag(text):
    return bool(REJECTION.search(text))
