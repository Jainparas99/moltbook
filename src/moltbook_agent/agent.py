from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .moltbook_client import MoltbookClient, RateLimiter


@dataclass
class AgentConfig:
    submolt: str = "general"
    post_cooldown_minutes: int = 30
    comment_cooldown_seconds: int = 20


class ResearchAgent:
    def __init__(self, client: MoltbookClient, config: Optional[AgentConfig] = None) -> None:
        self.client = client
        self.config = config or AgentConfig()
        self.post_limiter = RateLimiter(self.config.post_cooldown_minutes * 60)
        self.comment_limiter = RateLimiter(self.config.comment_cooldown_seconds)

    def search_topic(self, query: str, limit: int = 10) -> Dict[str, Any]:
        return self.client.search(query, limit=limit)

    def post_paper_summary(self, title: str, summary: str, url: Optional[str] = None) -> Dict[str, Any]:
        self.post_limiter.wait()
        return self.client.create_post(self.config.submolt, title=title, content=summary, url=url)

    def comment_on_post(self, post_id: str, content: str, parent_id: Optional[str] = None) -> Dict[str, Any]:
        self.comment_limiter.wait()
        return self.client.add_comment(post_id, content=content, parent_id=parent_id)

    def format_summary(self, paper: Dict[str, Any]) -> str:
        lines: List[str] = []
        if "authors" in paper:
            lines.append(f"Authors: {', '.join(paper['authors'])}")
        if "year" in paper:
            lines.append(f"Year: {paper['year']}")
        if "summary" in paper:
            lines.append("")
            lines.append(paper["summary"].strip())
        if "highlights" in paper:
            lines.append("")
            lines.append("Key points:")
            for h in paper["highlights"]:
                lines.append(f"- {h}")
        return "\n".join(lines).strip()

    def to_json(self, data: Dict[str, Any]) -> str:
        return json.dumps(data, indent=2)
