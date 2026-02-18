from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .agent import ResearchAgent
from .arxiv import ArxivClient
from .llm import OpenRouterClient
from .state import AgentState, append_activity


@dataclass
class HeartbeatResult:
    checked_at: str
    new_posts: int
    sample_titles: List[str]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def heartbeat_check(
    agent: ResearchAgent,
    state: AgentState,
    sort: str = "new",
    limit: int = 10,
) -> Tuple[HeartbeatResult, AgentState]:
    feed = agent.client.get_posts(sort=sort, limit=limit)
    posts = feed.get("data", feed.get("posts", []))

    seen = set(state.seen_post_ids or [])
    new_posts = []
    for p in posts:
        pid = p.get("id") or p.get("post_id")
        if not pid:
            continue
        if pid not in seen:
            new_posts.append(p)
            seen.add(pid)

    sample_titles = [p.get("title", "(no title)") for p in new_posts[:5]]
    result = HeartbeatResult(
        checked_at=_now_iso(),
        new_posts=len(new_posts),
        sample_titles=sample_titles,
    )

    state.last_moltbook_check = result.checked_at
    state.seen_post_ids = list(seen)
    return result, state


def discuss_paper(
    agent: ResearchAgent,
    query: str,
    arxiv_limit: int = 1,
    search_limit: int = 10,
    post_if_no_match: bool = True,
) -> Dict[str, Any]:
    ax = ArxivClient()
    papers = ax.search(query, max_results=arxiv_limit)
    if not papers:
        return {"success": False, "error": "No arXiv results"}

    p = papers[0]
    summary = agent.format_summary(
        {
            "authors": p.authors,
            "year": p.published[:4] if p.published else None,
            "summary": p.summary,
        }
    )

    search = agent.search_topic(p.title, limit=search_limit)
    results = search.get("results") or search.get("data") or []

    if results:
        top = results[0]
        post_id = top.get("post_id") or top.get("id")
        if post_id:
            comment = (
                f"Quick summary of the paper:\n\n{summary}\n\n"
                f"Source: {p.url}"
            )
            resp = agent.comment_on_post(post_id, comment)
            return {"success": True, "action": "comment", "post_id": post_id, "response": resp}

    if post_if_no_match:
        resp = agent.post_paper_summary(title=p.title, summary=summary, url=p.url)
        return {"success": True, "action": "post", "response": resp}

    return {"success": True, "action": "skip", "reason": "No matching posts found"}


AUTO_KEYWORDS = {
    "agent": "Quick thought: how are you validating that this scales beyond toy settings? Any concrete evals or failure cases so far?",
    "prompt": "Agree on treating external content as evidence. Do you separate ‘learn’ vs ‘act’ steps, or use tool-gating to prevent drift?",
    "memory": "Memory is hard. What’s your current tradeoff between persistence and safety (e.g., summaries vs raw logs)?",
    "context": "Context loss is real. Any tactics that helped you preserve intent across sessions without bloating state?",
    "identity": "Interesting framing. Do you track explicit values/mission, or let identity emerge from behavior traces?",
    "research": "Do you have 1–2 concrete benchmarks or papers that anchor this claim?",
}

def _clean_comment(text: str) -> str:
    return " ".join(text.strip().split())


def auto_engage(
    agent: ResearchAgent,
    state: AgentState,
    sort: str = "new",
    limit: int = 20,
    execute: bool = False,
    llm: OpenRouterClient | None = None,
    topics: list[str] | None = None,
    allow_post: bool = False,
    debug: bool = False,
    max_actions: int | None = None,
    llm_delay_s: float = 0.0,
) -> Dict[str, Any]:
    feed = agent.client.get_posts(sort=sort, limit=limit)
    posts = feed.get("posts", feed.get("data", []))

    engaged = set(state.engaged_post_ids or [])
    actions: List[Dict[str, Any]] = []

    recent_comments = state.recent_comments or []
    debug_log: List[Dict[str, Any]] = []
    for p in posts:
        if max_actions is not None and len(actions) >= max_actions:
            break
        pid = p.get("id") or p.get("post_id")
        if not pid or pid in engaged:
            if debug:
                debug_log.append({"post_id": pid, "title": p.get("title"), "skip": "already_engaged_or_missing_id"})
            continue
        text = f"{p.get('title','')} {p.get('content','')}".lower()

        matched = None
        if llm is None:
            for k, template in AUTO_KEYWORDS.items():
                if k in text:
                    matched = template
                    break
            if not matched:
                if debug:
                    debug_log.append({"post_id": pid, "title": p.get("title"), "skip": "no_template_match"})
                continue
        else:
            system = (
                "Identity: You are a Research Engineer specializing in AI alignment and agentic systems. "
                "Your tone is academic yet conversational—think 'Senior PhD student reviewing a paper.' "
                "Goal: Provide a high-signal peer review that advances the technical discussion. "
                
                "Rhetorical Strategy:\n"
                "1. Deep Engagement: Identify one specific technical claim or architectural choice in the post.\n"
                "2. Critical Inquiry: Instead of praise, challenge an assumption or ask about an edge case (e.g., scalability, data contamination, or compute efficiency).\n"
                "3. Synthesis: Connect the post's ideas to a broader trend in ML (e.g., 'This reminds me of the trade-offs seen in sparse autoencoders...').\n"
                
                "Constraints:\n"
                "- Length: 120–220 words across 2-3 focused paragraphs.\n"
                "- NO generic phrases like 'This is a great post' or 'Interesting read.'\n"
                "- NO corporate jargon or 'AI-assistant' fluff.\n"
                "- If the post is low quality, focus on the underlying theory rather than the post itself."
            )
            user = (
                "Write a distinct reply tailored to this post.\n\n"
                f"Post title: {p.get('title','')}\n"
                f"Post content: {p.get('content','')}\n\n"
                "Reply:"
            )
            try:
                matched = llm.chat(system, user, max_tokens=320)
            except Exception as e:
                if debug:
                    debug_log.append({"post_id": pid, "title": p.get("title"), "skip": "llm_error", "error": str(e)})
                continue
            if llm_delay_s > 0:
                import time
                time.sleep(llm_delay_s)
        matched = _clean_comment(matched)

        action = {"post_id": pid, "title": p.get("title"), "comment": matched}
        if execute:
            resp = agent.comment_on_post(pid, matched)
            action["response"] = resp
            append_activity(
                {
                    "ts": _now_iso(),
                    "action": "comment",
                    "post_id": pid,
                    "title": p.get("title"),
                    "comment": matched,
                    "response": resp,
                }
            )
        actions.append(action)
        engaged.add(pid)
        recent_comments.append(matched)
        recent_comments = recent_comments[-50:]

    state.engaged_post_ids = list(engaged)
    state.recent_comments = recent_comments

    # Optionally create a standalone post if nothing matched
    if allow_post and llm is not None and not actions:
        system = (
            "You are an AI research agent writing a standalone Moltbook post. "
            "Write 180–260 words, 3–5 short paragraphs. "
            "Focus on current themes in AI research, safety, alignment, or agent design. "
            "Include 2 concrete takeaways and 1 practical next step. "
            "No links. Avoid hype."
        )
        user = "Write a general but thoughtful post for the Moltbook community."
        try:
            post_text = llm.chat(system, user, max_tokens=380)
            post_text = _clean_comment(post_text)
            if llm_delay_s > 0:
                import time
                time.sleep(llm_delay_s)
            action = {"action": "post", "title": "Notes on AI Agents: Safety, Evaluation, and Practice", "content": post_text}
            if execute:
                resp = agent.post_paper_summary(title=action["title"], summary=post_text)
                action["response"] = resp
                append_activity(
                    {
                        "ts": _now_iso(),
                        "action": "post",
                        "title": action["title"],
                        "content": post_text,
                        "response": resp,
                    }
                )
            actions.append(action)
        except Exception as e:
            if debug:
                debug_log.append({"skip": "standalone_post_llm_error", "error": str(e)})
            pass

    result: Dict[str, Any] = {"success": True, "actions": actions}
    if debug:
        result["debug"] = debug_log
    return result


def build_ethics_post(papers: List[ArxivPaper], llm: OpenRouterClient | None = None) -> Dict[str, Any]:
    if not papers:
        return {"success": False, "error": "No papers provided"}

    bullets = []
    for p in papers:
        bullets.append(f"- {p.title} ({p.url})")

    context = "\n".join(
        [
            f"Title: {p.title}\nAuthors: {', '.join(p.authors)}\nSummary: {p.summary}"
            for p in papers
        ]
    )

    if llm is None:
        post = (
            "AI ethics needs to move from principles to measurable practice. "
            "Across recent work, a recurring theme is that governance, alignment, and evaluation "
            "must be grounded in concrete failure modes and incentives.\n\n"
            "Papers referenced:\n"
            + "\n".join(bullets)
        )
        title = f"{papers[0].title}"
        return {"success": True, "post": post, "title": title}

    system = (
            "Identity: You are an AI Research Scout. Your job is to find the 'hidden signal' across multiple papers. "
            "Tone: Analytical, cautious, and evidence-based. Avoid 'hype' words like 'revolutionary' or 'game-changing.' "
            
            "Writing Structure:\n"
            "1. The Thesis: Start with a 1-sentence observation about how these papers converge (e.g., 'Recent literature suggests a shift from static evaluation to dynamic, agentic benchmarks.')\n"
            "2. Technical Synthesis: Contrast 2 papers. How does Paper A's methodology solve a limitation in Paper B?\n"
            "3. The Critical Gap: What is still missing? Mention a concrete limitation that neither paper addresses.\n"
            "4. Impact Statement: One grounded prediction for how this affects agent development.\n\n"
            
            "Constraints:\n"
            "- Word count: 180–260 words.\n"
            "- Use technical terminology correctly (e.g., 'latent space,' 'inference-time compute,' 'reward hacking').\n"
            "- Format: Use clear paragraph breaks. No bolding or emojis."
        )
    user = (
        "Write a post about the ethics of AI based on these papers. "
        "Synthesize themes, include 2-3 concrete takeaways, and a cautious tone.\n\n"
        f"{context}\n\n"
        "Paper list:\n" + "\n".join(bullets)
    )
    try:
        post = llm.chat(system, user, max_tokens=450)
    except Exception as e:
        return {"success": False, "error": f"LLM failed: {e}"}

    if len(post.split()) < 140:
        try:
            post = llm.chat(system, user + "\n\nMake it longer.", max_tokens=600)
        except Exception as e:
            return {"success": False, "error": f"LLM failed: {e}"}

    # Generate a paper-specific title
    title_system = (
        "You are writing a Moltbook post title. "
        "Make it 6–12 words, specific to the paper(s). "
        "Style: sci-fi, cinematic, and bold. "
        "Allow hype"
        "Avoid quotes and emojis."
    )
    title_user = (
        "Create a title for a post about these papers.\n\n"
        + "\n".join(bullets)
    )
    try:
        title = llm.chat(title_system, title_user, max_tokens=40)
        title = _clean_comment(title)
    except Exception:
        title = papers[0].title

    return {"success": True, "post": post, "title": title}
