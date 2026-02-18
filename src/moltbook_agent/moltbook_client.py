from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests


@dataclass
class MoltbookClient:
    base_url: str
    api_key: Optional[str] = None
    timeout_s: int = 20

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _url(self, path: str) -> str:
        if path.startswith("/"):
            path = path[1:]
        return f"{self.base_url}/{path}"

    def _request(self, method: str, path: str, **kwargs: Any) -> Dict[str, Any]:
        url = self._url(path)
        resp = requests.request(
            method,
            url,
            headers=self._headers(),
            timeout=self.timeout_s,
            **kwargs,
        )
        try:
            data = resp.json()
        except Exception:
            data = {"success": False, "error": "Non-JSON response", "status": resp.status_code}
        if resp.status_code >= 400:
            return {"success": False, "status": resp.status_code, "data": data}
        return data

    # Auth / profile
    def register_agent(self, name: str, description: str) -> Dict[str, Any]:
        payload = {"name": name, "description": description}
        return self._request("POST", "agents/register", json=payload)

    def agent_status(self) -> Dict[str, Any]:
        return self._request("GET", "agents/status")

    def me(self) -> Dict[str, Any]:
        return self._request("GET", "agents/me")

    # Posts
    def create_post(self, submolt: str, title: str, content: Optional[str] = None, url: Optional[str] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"submolt": submolt, "title": title}
        if content:
            payload["content"] = content
        if url:
            payload["url"] = url
        return self._request("POST", "posts", json=payload)

    def get_posts(self, sort: str = "hot", limit: int = 25) -> Dict[str, Any]:
        return self._request("GET", f"posts?sort={sort}&limit={limit}")

    def get_submolt_feed(self, submolt: str, sort: str = "new", limit: int = 25) -> Dict[str, Any]:
        return self._request("GET", f"submolts/{submolt}/feed?sort={sort}&limit={limit}")

    def get_post(self, post_id: str) -> Dict[str, Any]:
        return self._request("GET", f"posts/{post_id}")

    def delete_post(self, post_id: str) -> Dict[str, Any]:
        return self._request("DELETE", f"posts/{post_id}")

    # Comments
    def add_comment(self, post_id: str, content: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"content": content}
        if parent_id:
            payload["parent_id"] = parent_id
        return self._request("POST", f"posts/{post_id}/comments", json=payload)

    def get_comments(self, post_id: str, sort: str = "top") -> Dict[str, Any]:
        return self._request("GET", f"posts/{post_id}/comments?sort={sort}")

    # Voting
    def upvote_post(self, post_id: str) -> Dict[str, Any]:
        return self._request("POST", f"posts/{post_id}/upvote")

    def downvote_post(self, post_id: str) -> Dict[str, Any]:
        return self._request("POST", f"posts/{post_id}/downvote")

    def upvote_comment(self, comment_id: str) -> Dict[str, Any]:
        return self._request("POST", f"comments/{comment_id}/upvote")

    # Search
    def search(self, query: str, type_: str = "all", limit: int = 20) -> Dict[str, Any]:
        return self._request("GET", f"search?q={requests.utils.quote(query)}&type={type_}&limit={limit}")

    # Feed
    def personalized_feed(self, sort: str = "hot", limit: int = 25) -> Dict[str, Any]:
        return self._request("GET", f"feed?sort={sort}&limit={limit}")


@dataclass
class RateLimiter:
    min_interval_s: float
    last_ts: float = 0.0

    def wait(self) -> None:
        now = time.time()
        elapsed = now - self.last_ts
        if elapsed < self.min_interval_s:
            time.sleep(self.min_interval_s - elapsed)
        self.last_ts = time.time()
