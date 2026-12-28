from graph.state import IntakeState
from providers.github_provider import GitHubProvider


def github_node(state: IntakeState) -> IntakeState:
    """
    Verify candidate GitHub facts from isolated PIIVault/contact URLs.
    Uses specific project GitHub URLs if present in resume, else top 3 pinned/recent repos.
    """
    pii_contacts = state.get("pii_contacts") or {}
    parsed_data = state.get("parsed_data") or {}

    profile_url = pii_contacts.get("github_url")
    project_urls = (
        pii_contacts.get("github_project_urls")
        or parsed_data.get("project_github_urls")
        or []
    )

    gh = GitHubProvider()
    facts = gh.verify_candidate_github(profile_url=profile_url, project_urls=project_urls)
    return {"github_facts": facts}
