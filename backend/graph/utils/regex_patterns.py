import re
from typing import Any
from urllib.parse import urlparse

URL_PATTERN = re.compile(
    r"(?:https?://|www\.)[^\s<>()\[\]{}\"']+|\b(?:github\.com|linkedin\.com)/[^\s<>()\[\]{}\"']+",
    re.IGNORECASE,
)

EMAIL_PATTERN = re.compile(
    r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b"
)

# Matches international/Indian phone numbers while avoiding years (2022-2026) or decimals (8.75).
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s\-.]?)?(?:\(\d{2,5}\)[\s\-.]?)?\d{3,5}[\s\-.]?\d{3,5}[\s\-.]?\d{2,5}(?!\d)"
)


def _is_valid_phone(candidate: str) -> bool:
    digits = re.sub(r"\D", "", candidate)
    # Require 10-15 digits, or 7-15 if prefixed with '+'
    if candidate.strip().startswith("+"):
        return 7 <= len(digits) <= 15
    if len(digits) < 10 or len(digits) > 15:
        return False
    # Reject 8-digit date ranges like 2022-2026 (only 8 digits anyway, caught above)
    return True


def _normalize_url(raw_url: str) -> str:
    cleaned = raw_url.rstrip(".,;:)>]}")
    if not cleaned.lower().startswith(("http://", "https://")):
        cleaned = "https://" + cleaned
    return cleaned


def _classify_github_url(url: str) -> tuple[bool, bool]:
    """Return (is_github, is_project_repo)."""
    parsed = urlparse(url)
    if "github.com" not in (parsed.netloc or "").lower():
        return False, False
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) >= 2 and parts[0].lower() not in {"orgs", "topics", "explore", "settings"}:
        return True, True
    if len(parts) == 1:
        return True, False
    return True, False


def redact_pii_and_extract_contacts(text: str) -> dict[str, Any]:
    """
    Deterministically extract emails, phone numbers, and URLs (GitHub, LinkedIn, other)
    and redact them from the text sent to LLM / embedding APIs.
    Candidate names are intentionally NOT filtered out.
    """
    source = text or ""

    emails: list[str] = []
    phones: list[str] = []
    github_profile_urls: list[str] = []
    github_project_urls: list[str] = []
    linkedin_urls: list[str] = []
    other_urls: list[str] = []

    def _replace_url(match: re.Match) -> str:
        norm = _normalize_url(match.group(0))
        lower = norm.lower()
        is_gh, is_proj = _classify_github_url(norm)
        if is_gh:
            if is_proj:
                if norm not in github_project_urls:
                    github_project_urls.append(norm)
            else:
                if norm not in github_profile_urls:
                    github_profile_urls.append(norm)
        elif "linkedin.com" in lower:
            if norm not in linkedin_urls:
                linkedin_urls.append(norm)
        else:
            if norm not in other_urls:
                other_urls.append(norm)
        return "[REDACTED_URL]"

    step1 = URL_PATTERN.sub(_replace_url, source)

    def _replace_email(match: re.Match) -> str:
        val = match.group(0)
        if val not in emails:
            emails.append(val)
        return "[REDACTED_EMAIL]"

    step2 = EMAIL_PATTERN.sub(_replace_email, step1)

    def _replace_phone(match: re.Match) -> str:
        val = match.group(0)
        if _is_valid_phone(val):
            cleaned = val.strip()
            if cleaned not in phones:
                phones.append(cleaned)
            return "[REDACTED_PHONE]"
        return val

    sanitized = PHONE_PATTERN.sub(_replace_phone, step2)

    primary_github_url = None
    if github_profile_urls:
        primary_github_url = github_profile_urls[0]
    elif github_project_urls:
        parsed = urlparse(github_project_urls[0])
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            primary_github_url = f"https://github.com/{parts[0]}"

    return {
        "sanitized_text": sanitized,
        "contacts": {
            "emails": emails,
            "phones": phones,
            "github_url": primary_github_url,
            "github_profile_urls": github_profile_urls,
            "github_project_urls": github_project_urls,
            "linkedin_url": linkedin_urls[0] if linkedin_urls else None,
            "linkedin_urls": linkedin_urls,
            "other_urls": other_urls,
        },
    }
