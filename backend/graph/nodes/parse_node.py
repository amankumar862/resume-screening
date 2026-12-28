from graph.state import IntakeState
from providers.llm_provider import LLMProvider


def parse_node(state: IntakeState) -> IntakeState:
    """Parse sanitized resume text into strict ParsedResumeSchema JSON without exposing PII."""
    sanitized_text = state.get("sanitized_text", "")
    pii_contacts = state.get("pii_contacts") or {}
    provider = LLMProvider()
    parsed, provider_used = provider.parse_resume(sanitized_text)

    parsed_dict = parsed.model_dump()
    # Deterministically populate project_github_urls from regex-isolated contacts (never raw PII leak)
    isolated_project_urls = pii_contacts.get("github_project_urls") or []
    if isolated_project_urls:
        parsed_dict["project_github_urls"] = isolated_project_urls

    return {
        "parsed_data": parsed_dict,
        "parse_provider": provider_used,
    }
