from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict


DEFAULT_STATE_PATH = Path(".data") / "state.json"
DEFAULT_ACTIVITY_PATH = Path(".data") / "activity.jsonl"


@dataclass
class AgentState:
    last_moltbook_check: str | None = None
    last_post_time: str | None = None
    seen_post_ids: list[str] | None = None
    engaged_post_ids: list[str] | None = None
    recent_comments: list[str] | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "last_moltbook_check": self.last_moltbook_check,
            "last_post_time": self.last_post_time,
            "seen_post_ids": self.seen_post_ids or [],
            "engaged_post_ids": self.engaged_post_ids or [],
            "recent_comments": self.recent_comments or [],
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "AgentState":
        return AgentState(
            last_moltbook_check=data.get("last_moltbook_check"),
            last_post_time=data.get("last_post_time"),
            seen_post_ids=list(data.get("seen_post_ids", [])),
            engaged_post_ids=list(data.get("engaged_post_ids", [])),
            recent_comments=list(data.get("recent_comments", [])),
        )


def load_state(path: Path = DEFAULT_STATE_PATH) -> AgentState:
    if not path.exists():
        return AgentState(seen_post_ids=[], engaged_post_ids=[], recent_comments=[])
    try:
        data = json.loads(path.read_text())
        return AgentState.from_dict(data)
    except Exception:
        return AgentState(seen_post_ids=[], engaged_post_ids=[], recent_comments=[])


def save_state(state: AgentState, path: Path = DEFAULT_STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state.to_dict(), indent=2))


def append_activity(event: dict, path: Path = DEFAULT_ACTIVITY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")
