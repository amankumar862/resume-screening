from graph.state import IntakeState
from graph.utils.regex_patterns import redact_pii_and_extract_contacts


def pii_filter_node(state: IntakeState) -> IntakeState:
    """Deterministically extract emails, phones, and URLs into isolated contacts and redact from text."""
    raw_text = state.get("raw_text", "")
    result = redact_pii_and_extract_contacts(raw_text)
    return {
        "sanitized_text": result["sanitized_text"],
        "pii_contacts": result["contacts"],
    }
