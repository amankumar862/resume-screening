import base64
import re
from typing import Any, Optional
from urllib.parse import urlparse
import requests

from config import Config

GITHUB_REST_BASE = "https://api.github.com"
GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"

PINNED_REPOS_QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          nameWithOwner
          isFork
          url
          description
          stargazerCount
          primaryLanguage { name }
        }
      }
    }
  }
}
"""


def parse_github_target(url: str) -> tuple[Optional[str], Optional[str]]:
    """Extract (owner, repo) or (username, None) from a GitHub URL."""
    if not url:
        return None, None
    cleaned = url.strip()
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned
    parsed = urlparse(cleaned)
    if "github.com" not in (parsed.netloc or "").lower():
        return None, None
    parts = [p for p in parsed.path.split("/") if p]
    if not parts:
        return None, None
    owner = parts[0]
    if owner.lower() in {"orgs", "topics", "explore", "settings", "features", "marketplace", "sponsors"}:
        return None, None
    if len(parts) >= 2:
        repo = re.sub(r"\.git$", "", parts[1], flags=re.IGNORECASE)
        if repo.lower() not in {"repositories", "stars", "followers", "following", "tab"}:
            return owner, repo
    return owner, None


class GitHubProvider:
    """GitHub REST & GraphQL client for technical fact-grounding."""

    def __init__(self, token: Optional[str] = None, timeout: int = 8):
        self.token = token if token is not None else Config.GITHUB_TOKEN
        self.timeout = timeout

    def _headers(self, accept: str = "application/vnd.github+json") -> dict[str, str]:
        headers = {
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "deterministic-resume-screener",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _get_json(self, url: str) -> tuple[Optional[Any], Optional[str]]:
        try:
            resp = requests.get(url, headers=self._headers(), timeout=self.timeout)
            if resp.status_code == 200:
                return resp.json(), None
            return None, f"HTTP {resp.status_code}"
        except requests.RequestException as exc:
            return None, str(exc)

    def fetch_pinned_repos(self, username: str, limit: int = 3) -> list[tuple[str, str]]:
        """Query GitHub GraphQL for user's own non-fork pinned repositories."""
        if not self.token:
            return []
        try:
            resp = requests.post(
                GITHUB_GRAPHQL_URL,
                headers=self._headers(),
                json={"query": PINNED_REPOS_QUERY, "variables": {"login": username}},
                timeout=self.timeout,
            )
            if resp.status_code != 200:
                return []
            payload = resp.json()
            nodes = (
                payload.get("data", {})
                .get("user", {})
                .get("pinnedItems", {})
                .get("nodes", [])
            )
            repos: list[tuple[str, str]] = []
            for node in nodes or []:
                if not node or node.get("isFork"):
                    continue
                nwo = node.get("nameWithOwner") or ""
                if "/" in nwo:
                    owner, repo = nwo.split("/", 1)
                    if owner.lower() == username.lower():
                        repos.append((owner, repo))
                if len(repos) >= limit:
                    break
            return repos
        except requests.RequestException:
            return []

    def fetch_recent_repos(self, username: str, limit: int = 3) -> list[tuple[str, str]]:
        """Fallback REST call for non-fork repos sorted by recent push."""
        url = f"{GITHUB_REST_BASE}/users/{username}/repos?sort=pushed&direction=desc&per_page=30"
        data, _ = self._get_json(url)
        if not isinstance(data, list):
            return []
        repos: list[tuple[str, str]] = []
        for item in data:
            if item.get("fork"):
                continue
            name = item.get("name")
            owner = (item.get("owner") or {}).get("login") or username
            if name:
                repos.append((owner, name))
            if len(repos) >= limit:
                break
        return repos

    def fetch_repo_details(self, owner: str, repo: str) -> dict[str, Any]:
        """Fetch metadata, language bytes, SBOM packages, and README for a repository."""
        base = f"{GITHUB_REST_BASE}/repos/{owner}/{repo}"
        meta, meta_err = self._get_json(base)
        if not isinstance(meta, dict):
            return {
                "full_name": f"{owner}/{repo}",
                "verified": False,
                "error": meta_err or "Repository unavailable",
            }

        languages_data, _ = self._get_json(f"{base}/languages")
        languages = languages_data if isinstance(languages_data, dict) else {}

        sbom_data, _ = self._get_json(f"{base}/dependency-graph/sbom")
        sbom_packages: list[str] = []
        if isinstance(sbom_data, dict):
            for pkg in sbom_data.get("sbom", {}).get("packages", []):
                pkg_name = pkg.get("name")
                if pkg_name and pkg_name != f"com.github.{owner}/{repo}":
                    sbom_packages.append(pkg_name)
        sbom_packages = sorted(set(sbom_packages))[:60]

        readme_data, _ = self._get_json(f"{base}/readme")
        readme_excerpt = ""
        if isinstance(readme_data, dict) and readme_data.get("content"):
            try:
                decoded = base64.b64decode(readme_data["content"]).decode("utf-8", errors="ignore")
                cleaned = re.sub(r"\s+", " ", decoded).strip()
                readme_excerpt = cleaned[:1200]
            except Exception:
                readme_excerpt = ""

        return {
            "full_name": meta.get("full_name", f"{owner}/{repo}"),
            "html_url": meta.get("html_url", f"https://github.com/{owner}/{repo}"),
            "description": meta.get("description") or "",
            "topics": meta.get("topics") or [],
            "stargazers_count": meta.get("stargazers_count", 0),
            "forks_count": meta.get("forks_count", 0),
            "default_branch": meta.get("default_branch", "main"),
            "pushed_at": meta.get("pushed_at"),
            "is_fork": bool(meta.get("fork")),
            "languages": languages,
            "sbom_packages": sbom_packages,
            "readme_excerpt": readme_excerpt,
            "verified": True,
        }

    def verify_candidate_github(
        self,
        profile_url: Optional[str] = None,
        project_urls: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """
        Verify candidate GitHub facts deterministically.

        Rule: If resume contained specific project GitHub URLs, use ONLY those;
        otherwise fetch top 3 pinned repos (with fallback to recent non-fork repos).
        """
        specific_targets: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        inferred_username: Optional[str] = None

        for url in project_urls or []:
            owner, repo = parse_github_target(url)
            if owner and not inferred_username:
                inferred_username = owner
            if owner and repo:
                key = (owner.lower(), repo.lower())
                if key not in seen:
                    seen.add(key)
                    specific_targets.append((owner, repo))

        if not specific_targets and profile_url:
            owner, repo = parse_github_target(profile_url)
            if owner and repo:
                specific_targets.append((owner, repo))
            elif owner:
                inferred_username = owner

        selection_mode = "none"
        targets: list[tuple[str, str]] = []

        if specific_targets:
            selection_mode = "resume_project_urls"
            targets = specific_targets[:5]
        elif inferred_username:
            pinned = self.fetch_pinned_repos(inferred_username, limit=3)
            if pinned:
                selection_mode = "pinned_top_3"
                targets = pinned
            else:
                recent = self.fetch_recent_repos(inferred_username, limit=3)
                if recent:
                    selection_mode = "recent_non_fork_top_3"
                    targets = recent

        repositories: list[dict[str, Any]] = []
        aggregated_languages: dict[str, int] = {}
        aggregated_packages: set[str] = set()
        summary_chunks: list[str] = []

        for owner, repo in targets:
            details = self.fetch_repo_details(owner, repo)
            repositories.append(details)
            if details.get("verified"):
                for lang, byte_count in (details.get("languages") or {}).items():
                    aggregated_languages[lang] = aggregated_languages.get(lang, 0) + int(byte_count or 0)
                for pkg in details.get("sbom_packages") or []:
                    aggregated_packages.add(pkg)
                summary_chunks.append(
                    " ".join(
                        filter(
                            None,
                            [
                                details.get("full_name"),
                                details.get("description"),
                                " ".join(details.get("topics") or []),
                                " ".join((details.get("languages") or {}).keys()),
                                " ".join(details.get("sbom_packages") or []),
                                details.get("readme_excerpt"),
                            ],
                        )
                    )
                )

        verified_count = sum(1 for r in repositories if r.get("verified"))
        sorted_languages = [
            lang for lang, _ in sorted(aggregated_languages.items(), key=lambda kv: (-kv[1], kv[0]))
        ]
        sorted_packages = sorted(aggregated_packages)

        return {
            "username": inferred_username,
            "selection_mode": selection_mode,
            "requested_repo_count": len(targets),
            "verified_repo_count": verified_count,
            "repositories": repositories,
            "languages": sorted_languages,
            "language_bytes": aggregated_languages,
            "sbom_packages": sorted_packages,
            "verified_summary_text": "\n".join(summary_chunks).strip(),
        }
