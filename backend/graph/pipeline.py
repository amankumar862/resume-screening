from typing import Any
from langgraph.graph import END, START, StateGraph

from graph.nodes.eligibility_node import check_candidate_eligibility, eligibility_node
from graph.nodes.github_node import github_node
from graph.nodes.parse_node import parse_node
from graph.nodes.pii_filter_node import pii_filter_node
from graph.nodes.rank_node import rank_node
from graph.nodes.retrieve_node import retrieve_node
from graph.nodes.vectorize_node import vectorize_node
from graph.state import IntakeState, ScoringState


def _build_intake_graph():
    builder = StateGraph(IntakeState)
    builder.add_node("pii_filter", pii_filter_node)
    builder.add_node("parse", parse_node)
    builder.add_node("github", github_node)

    builder.add_edge(START, "pii_filter")
    builder.add_edge("pii_filter", "parse")
    builder.add_edge("parse", "github")
    builder.add_edge("github", END)
    return builder.compile()


def _build_scoring_graph():
    builder = StateGraph(ScoringState)
    builder.add_node("eligibility", eligibility_node)
    builder.add_node("vectorize", vectorize_node)
    builder.add_node("retrieve", retrieve_node)
    builder.add_node("rank", rank_node)

    builder.add_edge(START, "eligibility")
    builder.add_edge("eligibility", "vectorize")
    builder.add_edge("vectorize", "retrieve")
    builder.add_edge("retrieve", "rank")
    builder.add_edge("rank", END)
    return builder.compile()


intake_graph = _build_intake_graph()
scoring_graph = _build_scoring_graph()


def build_jd_scoring_text(*, role: str, requirement: str, target_skills: list[str] | None = None) -> str:
    skills_str = ", ".join(target_skills or [])
    return "\n".join(filter(None, [f"Role: {role}", f"Target Skills: {skills_str}" if skills_str else "", requirement])).strip()


def build_candidate_scoring_text(
    *,
    skills: list[str] | None = None,
    programming_languages: list[str] | None = None,
    achievements: list[str] | None = None,
    resume_summary: str | None = None,
    sanitized_text: str | None = None,
    github_data: dict[str, Any] | None = None,
) -> str:
    """Combine PII-stripped candidate profile text with verified GitHub facts."""
    gh = github_data or {}
    parts = [
        f"Programming Languages: {', '.join(programming_languages or [])}" if programming_languages else "",
        f"Skills: {', '.join(skills or [])}" if skills else "",
        f"Achievements: {'; '.join(achievements or [])}" if achievements else "",
        resume_summary or "",
        sanitized_text or "",
        f"Verified GitHub Languages: {', '.join(gh.get('languages') or [])}" if gh.get("languages") else "",
        f"Verified GitHub SBOM Packages: {', '.join(gh.get('sbom_packages') or [])}" if gh.get("sbom_packages") else "",
        gh.get("verified_summary_text") or "",
    ]
    return "\n".join(p for p in parts if p and p.strip()).strip()


__all__ = [
    "intake_graph",
    "scoring_graph",
    "check_candidate_eligibility",
    "build_candidate_scoring_text",
    "build_jd_scoring_text",
]
