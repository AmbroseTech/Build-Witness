from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.core.security import create_signed_state, verify_hmac_sha256


@dataclass
class DiscoveredRepository:
    external_repo_id: str
    full_name: str
    html_url: str
    default_branch: str = "main"
    is_private: bool = False


@dataclass
class NormalizedRawEvent:
    external_id: str
    event_type: str
    title: str
    description: str
    actor: str
    event_timestamp: datetime
    source_url: str | None = None
    related_entity: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    evidence: list[dict[str, Any]] = field(default_factory=list)


class BaseIntegrationAdapter(ABC):
    provider: str = ""
    display_name: str = ""
    category: str = "code"
    supports_webhooks: bool = False

    def is_configured(self) -> bool:
        return False

    def setup_instructions(self) -> str:
        return f"Configure {self.display_name} OAuth credentials or personal access token to connect."

    def build_oauth_url(self, workspace_id: str, redirect_uri: str) -> str | None:
        return None

    @abstractmethod
    def validate_connection(self, access_token: str, http_client: httpx.Client | None = None) -> dict[str, Any]:
        raise NotImplementedError

    def discover_repositories(
        self, access_token: str, http_client: httpx.Client | None = None
    ) -> list[DiscoveredRepository]:
        return []

    def fetch_events(
        self,
        access_token: str,
        repo_full_name: str,
        since: datetime | None = None,
        http_client: httpx.Client | None = None,
    ) -> list[NormalizedRawEvent]:
        return []

    def verify_webhook(self, payload: bytes, signature: str) -> bool:
        return False

    def parse_webhook(self, event_name: str, payload: dict[str, Any]) -> list[NormalizedRawEvent]:
        return []


class GitHubAdapter(BaseIntegrationAdapter):
    provider = "github"
    display_name = "GitHub"
    category = "code"
    supports_webhooks = True
    api_base = "https://api.github.com"

    def is_configured(self) -> bool:
        return get_settings().github_oauth_configured

    def setup_instructions(self) -> str:
        return "Connect via GitHub OAuth (GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET) or a GitHub Personal Access Token."

    def build_oauth_url(self, workspace_id: str, redirect_uri: str) -> str | None:
        settings = get_settings()
        if not settings.github_oauth_configured:
            return None
        state = create_signed_state({"provider": "github", "workspace_id": workspace_id, "redirect_uri": redirect_uri})
        params = {
            "client_id": settings.github_client_id,
            "redirect_uri": redirect_uri,
            "scope": "read:user repo",
            "state": state,
        }
        return f"https://github.com/login/oauth/authorize?{urlencode(params)}"

    def _headers(self, access_token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def validate_connection(self, access_token: str, http_client: httpx.Client | None = None) -> dict[str, Any]:
        client = http_client or httpx.Client(timeout=10.0)
        close = http_client is None
        try:
            resp = client.get(f"{self.api_base}/user", headers=self._headers(access_token))
            if resp.status_code != 200:
                raise ValueError(f"GitHub authentication failed (HTTP {resp.status_code})")
            data = resp.json()
            return {
                "account_name": data.get("login") or data.get("name") or "github-user",
                "external_account_id": str(data.get("id", "")),
                "rate_limit_remaining": int(resp.headers.get("X-RateLimit-Remaining", "5000")),
            }
        finally:
            if close:
                client.close()

    def discover_repositories(
        self, access_token: str, http_client: httpx.Client | None = None
    ) -> list[DiscoveredRepository]:
        client = http_client or httpx.Client(timeout=10.0)
        close = http_client is None
        try:
            resp = client.get(
                f"{self.api_base}/user/repos",
                params={"sort": "updated", "per_page": 50},
                headers=self._headers(access_token),
            )
            if resp.status_code != 200:
                return []
            return [
                DiscoveredRepository(
                    external_repo_id=str(r["id"]),
                    full_name=r["full_name"],
                    html_url=r.get("html_url", ""),
                    default_branch=r.get("default_branch", "main"),
                    is_private=bool(r.get("private", False)),
                )
                for r in resp.json()
            ]
        finally:
            if close:
                client.close()

    def fetch_events(
        self,
        access_token: str,
        repo_full_name: str,
        since: datetime | None = None,
        http_client: httpx.Client | None = None,
    ) -> list[NormalizedRawEvent]:
        events: list[NormalizedRawEvent] = []
        client = http_client or httpx.Client(timeout=15.0)
        close = http_client is None
        try:
            # Commits
            params: dict[str, Any] = {"per_page": 30}
            if since:
                params["since"] = since.isoformat()
            commits_resp = client.get(
                f"{self.api_base}/repos/{repo_full_name}/commits",
                params=params,
                headers=self._headers(access_token),
            )
            if commits_resp.status_code == 200:
                for c in commits_resp.json():
                    sha = c.get("sha", "")
                    commit_obj = c.get("commit", {})
                    msg = (commit_obj.get("message") or "").strip()
                    first_line = msg.splitlines()[0] if msg else f"Commit {sha[:7]}"
                    ts_str = (commit_obj.get("author") or {}).get("date") or datetime.now(timezone.utc).isoformat()
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    events.append(
                        NormalizedRawEvent(
                            external_id=f"commit:{sha}",
                            event_type="code_commit",
                            title=first_line[:300],
                            description=msg,
                            actor=(c.get("author") or {}).get("login")
                            or (commit_obj.get("author") or {}).get("name")
                            or "developer",
                            event_timestamp=ts,
                            source_url=c.get("html_url"),
                            related_entity=repo_full_name,
                            metadata={"sha": sha, "repo": repo_full_name},
                            evidence=[{"type": "commit_sha", "label": f"Commit {sha[:7]}", "url": c.get("html_url")}],
                        )
                    )

            # Pull requests
            prs_resp = client.get(
                f"{self.api_base}/repos/{repo_full_name}/pulls",
                params={"state": "all", "per_page": 20},
                headers=self._headers(access_token),
            )
            if prs_resp.status_code == 200:
                for pr in prs_resp.json():
                    merged = bool(pr.get("merged_at"))
                    ev_type = "pull_request_merged" if merged else "pull_request_opened"
                    ts_raw = pr.get("merged_at") or pr.get("updated_at") or pr.get("created_at")
                    ts = (
                        datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                        if ts_raw
                        else datetime.now(timezone.utc)
                    )
                    events.append(
                        NormalizedRawEvent(
                            external_id=f"pr:{pr['number']}:{ev_type}",
                            event_type=ev_type,
                            title=f"PR #{pr['number']}: {pr.get('title', 'Pull Request')}"[:300],
                            description=pr.get("body") or "",
                            actor=(pr.get("user") or {}).get("login") or "developer",
                            event_timestamp=ts,
                            source_url=pr.get("html_url"),
                            related_entity=f"{repo_full_name}#{pr['number']}",
                            metadata={"pr_number": pr["number"], "repo": repo_full_name, "merged": merged},
                            evidence=[{"type": "pr_link", "label": f"PR #{pr['number']}", "url": pr.get("html_url")}],
                        )
                    )

            # Releases
            rel_resp = client.get(
                f"{self.api_base}/repos/{repo_full_name}/releases",
                params={"per_page": 10},
                headers=self._headers(access_token),
            )
            if rel_resp.status_code == 200:
                for rel in rel_resp.json():
                    ts_raw = rel.get("published_at") or rel.get("created_at")
                    ts = (
                        datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                        if ts_raw
                        else datetime.now(timezone.utc)
                    )
                    tag = rel.get("tag_name") or "release"
                    events.append(
                        NormalizedRawEvent(
                            external_id=f"release:{rel.get('id', tag)}",
                            event_type="release_published",
                            title=f"Released {rel.get('name') or tag}"[:300],
                            description=rel.get("body") or "",
                            actor=(rel.get("author") or {}).get("login") or "developer",
                            event_timestamp=ts,
                            source_url=rel.get("html_url"),
                            related_entity=f"{repo_full_name}@{tag}",
                            metadata={"tag": tag, "repo": repo_full_name},
                            evidence=[{"type": "release", "label": f"Release {tag}", "url": rel.get("html_url")}],
                        )
                    )
        finally:
            if close:
                client.close()
        return events

    def verify_webhook(self, payload: bytes, signature: str) -> bool:
        secret = get_settings().github_webhook_secret
        return verify_hmac_sha256(secret, payload, signature)

    def parse_webhook(self, event_name: str, payload: dict[str, Any]) -> list[NormalizedRawEvent]:
        events: list[NormalizedRawEvent] = []
        repo_name = (payload.get("repository") or {}).get("full_name", "unknown/repo")
        now = datetime.now(timezone.utc)

        if event_name == "push":
            for c in payload.get("commits", []):
                sha = c.get("id", "")
                msg = (c.get("message") or "").strip()
                ts_raw = c.get("timestamp")
                ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00")) if ts_raw else now
                events.append(
                    NormalizedRawEvent(
                        external_id=f"commit:{sha}",
                        event_type="code_commit",
                        title=(msg.splitlines()[0] if msg else f"Commit {sha[:7]}")[:300],
                        description=msg,
                        actor=(c.get("author") or {}).get("username") or (c.get("author") or {}).get("name") or "developer",
                        event_timestamp=ts,
                        source_url=c.get("url"),
                        related_entity=repo_name,
                        metadata={"sha": sha, "repo": repo_name},
                    )
                )
        elif event_name == "pull_request":
            pr = payload.get("pull_request") or {}
            action = payload.get("action", "")
            merged = bool(pr.get("merged"))
            ev_type = "pull_request_merged" if merged else "pull_request_opened"
            if action in ("opened", "closed", "reopened", "synchronize"):
                events.append(
                    NormalizedRawEvent(
                        external_id=f"pr:{pr.get('number')}:{ev_type}",
                        event_type=ev_type,
                        title=f"PR #{pr.get('number')}: {pr.get('title', '')}"[:300],
                        description=pr.get("body") or "",
                        actor=(pr.get("user") or {}).get("login") or "developer",
                        event_timestamp=now,
                        source_url=pr.get("html_url"),
                        related_entity=f"{repo_name}#{pr.get('number')}",
                        metadata={"pr_number": pr.get("number"), "repo": repo_name, "merged": merged},
                    )
                )
        elif event_name == "release":
            rel = payload.get("release") or {}
            tag = rel.get("tag_name") or "release"
            events.append(
                NormalizedRawEvent(
                    external_id=f"release:{rel.get('id', tag)}",
                    event_type="release_published",
                    title=f"Released {rel.get('name') or tag}"[:300],
                    description=rel.get("body") or "",
                    actor=(rel.get("author") or {}).get("login") or "developer",
                    event_timestamp=now,
                    source_url=rel.get("html_url"),
                    related_entity=f"{repo_name}@{tag}",
                    metadata={"tag": tag, "repo": repo_name},
                )
            )
        return events


class GitLabAdapter(BaseIntegrationAdapter):
    provider = "gitlab"
    display_name = "GitLab"
    category = "code"
    supports_webhooks = True

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.gitlab_client_id and s.gitlab_client_secret)

    def validate_connection(self, access_token: str, http_client: httpx.Client | None = None) -> dict[str, Any]:
        client = http_client or httpx.Client(timeout=10.0)
        close = http_client is None
        try:
            resp = client.get("https://gitlab.com/api/v4/user", headers={"PRIVATE-TOKEN": access_token})
            if resp.status_code != 200:
                raise ValueError(f"GitLab authentication failed (HTTP {resp.status_code})")
            data = resp.json()
            return {"account_name": data.get("username", "gitlab-user"), "external_account_id": str(data.get("id", ""))}
        finally:
            if close:
                client.close()


class BitbucketAdapter(BaseIntegrationAdapter):
    provider = "bitbucket"
    display_name = "Bitbucket"
    category = "code"
    supports_webhooks = True

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(s.bitbucket_client_id and s.bitbucket_client_secret)

    def validate_connection(self, access_token: str, http_client: httpx.Client | None = None) -> dict[str, Any]:
        client = http_client or httpx.Client(timeout=10.0)
        close = http_client is None
        try:
            resp = client.get(
                "https://api.bitbucket.org/2.0/user", headers={"Authorization": f"Bearer {access_token}"}
            )
            if resp.status_code != 200:
                raise ValueError(f"Bitbucket authentication failed (HTTP {resp.status_code})")
            data = resp.json()
            return {
                "account_name": data.get("username", "bitbucket-user"),
                "external_account_id": str(data.get("uuid", "")),
            }
        finally:
            if close:
                client.close()


class GenericTokenAdapter(BaseIntegrationAdapter):
    """Extensible connector for Linear, Jira, Notion, Slack, Discord."""

    def __init__(self, provider: str, display_name: str, category: str, verify_url: str) -> None:
        self.provider = provider
        self.display_name = display_name
        self.category = category
        self.verify_url = verify_url

    def validate_connection(self, access_token: str, http_client: httpx.Client | None = None) -> dict[str, Any]:
        if not access_token or len(access_token.strip()) < 8:
            raise ValueError(f"Valid {self.display_name} API token is required")
        client = http_client or httpx.Client(timeout=10.0)
        close = http_client is None
        try:
            resp = client.get(self.verify_url, headers={"Authorization": f"Bearer {access_token}"})
            if resp.status_code >= 400:
                raise ValueError(f"{self.display_name} token verification failed (HTTP {resp.status_code})")
            return {"account_name": f"{self.display_name} Workspace", "external_account_id": self.provider}
        finally:
            if close:
                client.close()


ADAPTER_REGISTRY: dict[str, BaseIntegrationAdapter] = {
    "github": GitHubAdapter(),
    "gitlab": GitLabAdapter(),
    "bitbucket": BitbucketAdapter(),
    "linear": GenericTokenAdapter("linear", "Linear", "issues", "https://api.linear.app/graphql"),
    "jira": GenericTokenAdapter("jira", "Jira", "issues", "https://api.atlassian.com/me"),
    "notion": GenericTokenAdapter("notion", "Notion", "docs", "https://api.notion.com/v1/users/me"),
    "slack": GenericTokenAdapter("slack", "Slack", "communication", "https://slack.com/api/auth.test"),
    "discord": GenericTokenAdapter("discord", "Discord", "communication", "https://discord.com/api/v10/users/@me"),
}


def get_adapter(provider: str) -> BaseIntegrationAdapter:
    adapter = ADAPTER_REGISTRY.get(provider.lower())
    if not adapter:
        raise ValueError(f"Unsupported integration provider: {provider}")
    return adapter
