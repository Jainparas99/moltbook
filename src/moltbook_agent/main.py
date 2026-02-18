from __future__ import annotations

import argparse
import json
import time
from typing import Any, Dict

from .agent import ResearchAgent
from .config import get_settings
from .llm import OpenRouterClient, GeminiClient
from .moltbook_client import MoltbookClient
from .arxiv import ArxivClient
from .state import load_state, save_state, DEFAULT_ACTIVITY_PATH
from .workflows import discuss_paper, heartbeat_check, auto_engage, build_ethics_post


def _print(data: Dict[str, Any]) -> None:
    print(json.dumps(data, indent=2))


def build_client() -> MoltbookClient:
    settings = get_settings()
    return MoltbookClient(base_url=settings.base_url, api_key=settings.api_key)


def build_llm() -> OpenRouterClient | None:
    settings = get_settings()
    if settings.gemini_api_key:
        model = settings.gemini_model or "gemini-1.5-flash"
        return GeminiClient(
            api_key=settings.gemini_api_key,
            base_url=settings.gemini_base_url,
            model=model,
        )
    if settings.openrouter_api_key:
        model = settings.openrouter_model or "anthropic/claude-3.5-sonnet"
        return OpenRouterClient(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
            model=model,
        )
    return None


def cmd_register(args: argparse.Namespace) -> int:
    client = build_client()
    resp = client.register_agent(args.name, args.description)
    _print(resp)
    return 0


def cmd_status(_: argparse.Namespace) -> int:
    client = build_client()
    resp = client.agent_status()
    _print(resp)
    return 0


def cmd_feed(args: argparse.Namespace) -> int:
    client = build_client()
    resp = client.get_posts(sort=args.sort, limit=args.limit)
    _print(resp)
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    client = build_client()
    resp = client.search(args.query, type_=args.type, limit=args.limit)
    _print(resp)
    return 0


def cmd_post(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    if args.dry_run:
        _print({"success": True, "title": args.title, "content": args.content, "url": args.url})
        return 0
    resp = agent.post_paper_summary(args.title, args.content, args.url)
    _print(resp)
    return 0


def cmd_comment(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    resp = agent.comment_on_post(args.post_id, args.content, args.parent_id)
    _print(resp)
    return 0


def cmd_arxiv(args: argparse.Namespace) -> int:
    ax = ArxivClient()
    papers = ax.search(args.query, max_results=args.limit)
    data = [p.__dict__ for p in papers]
    _print({"success": True, "results": data})
    return 0


def cmd_post_arxiv(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    ax = ArxivClient()
    papers = ax.search(args.query, max_results=1)
    if not papers:
        _print({"success": False, "error": "No results"})
        return 1
    p = papers[0]
    summary = agent.format_summary(
        {
            "authors": p.authors,
            "year": p.published[:4] if p.published else None,
            "summary": p.summary,
        }
    )
    resp = agent.post_paper_summary(title=p.title, summary=summary, url=p.url)
    _print(resp)
    return 0


def cmd_post_ethics(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    llm = build_llm()
    ax = ArxivClient()
    ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    papers = ax.fetch_by_ids(ids)
    result = build_ethics_post(papers, llm=llm)
    if not result.get("success"):
        _print(result)
        return 1
    if args.dry_run:
        _print(result)
        return 0
    post = result["post"]
    title = args.title or result.get("title") or "On the Ethics of AI: What Recent Papers Converge On"
    resp = agent.post_paper_summary(title=title, summary=post)
    _print(resp)
    return 0


def cmd_heartbeat(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    state = load_state()
    result, new_state = heartbeat_check(agent, state, sort=args.sort, limit=args.limit)
    save_state(new_state)
    _print({
        "success": True,
        "checked_at": result.checked_at,
        "new_posts": result.new_posts,
        "sample_titles": result.sample_titles,
    })
    return 0


def cmd_heartbeat_loop(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    interval_s = args.interval_minutes * 60
    while True:
        state = load_state()
        result, new_state = heartbeat_check(agent, state, sort=args.sort, limit=args.limit)
        save_state(new_state)
        _print({
            "success": True,
            "checked_at": result.checked_at,
            "new_posts": result.new_posts,
            "sample_titles": result.sample_titles,
            "next_check_in_minutes": args.interval_minutes,
        })
        time.sleep(interval_s)


def cmd_discuss(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    state = load_state()
    resp = discuss_paper(
        agent,
        query=args.query,
        arxiv_limit=1,
        search_limit=args.search_limit,
        post_if_no_match=not args.no_post,
    )
    state.last_post_time = state.last_post_time or None
    save_state(state)
    _print(resp)
    return 0


def cmd_activity(args: argparse.Namespace) -> int:
    path = DEFAULT_ACTIVITY_PATH
    if not path.exists():
        _print({"success": True, "events": []})
        return 0
    lines = path.read_text().splitlines()
    tail = lines[-args.limit :] if args.limit else lines
    events = [json.loads(l) for l in tail if l.strip()]
    _print({"success": True, "events": events})
    return 0


def cmd_auto(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    state = load_state()
    llm = build_llm() if args.llm else None
    resp = auto_engage(
        agent,
        state,
        sort=args.sort,
        limit=args.limit,
        execute=args.execute,
        llm=llm,
        topics=args.topics.split(",") if args.topics else None,
        allow_post=args.post,
        debug=args.debug,
        max_actions=args.max_actions,
        llm_delay_s=args.llm_delay_s,
    )
    save_state(state)
    _print(resp)
    return 0


def cmd_auto_loop(args: argparse.Namespace) -> int:
    client = build_client()
    agent = ResearchAgent(client)
    interval_s = args.interval_minutes * 60
    while True:
        state = load_state()
        llm = build_llm() if args.llm else None
        resp = auto_engage(
            agent,
            state,
            sort=args.sort,
            limit=args.limit,
            execute=args.execute,
            llm=llm,
            topics=args.topics.split(",") if args.topics else None,
            allow_post=args.post,
            debug=args.debug,
            max_actions=args.max_actions,
            llm_delay_s=args.llm_delay_s,
        )
        save_state(state)
        _print(resp)
        time.sleep(interval_s)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="moltbook-agent")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("register")
    r.add_argument("name")
    r.add_argument("description")
    r.set_defaults(func=cmd_register)

    s = sub.add_parser("status")
    s.set_defaults(func=cmd_status)

    f = sub.add_parser("feed")
    f.add_argument("--sort", default="hot", choices=["hot", "new", "top", "rising"])
    f.add_argument("--limit", type=int, default=10)
    f.set_defaults(func=cmd_feed)

    se = sub.add_parser("search")
    se.add_argument("query")
    se.add_argument("--type", default="all", choices=["all", "posts", "comments"])
    se.add_argument("--limit", type=int, default=10)
    se.set_defaults(func=cmd_search)

    po = sub.add_parser("post")
    po.add_argument("title")
    po.add_argument("content")
    po.add_argument("--url")
    po.add_argument("--dry-run", action="store_true", help="Print only, do not post")
    po.set_defaults(func=cmd_post)

    co = sub.add_parser("comment")
    co.add_argument("post_id")
    co.add_argument("content")
    co.add_argument("--parent-id")
    co.set_defaults(func=cmd_comment)

    ax = sub.add_parser("arxiv")
    ax.add_argument("query")
    ax.add_argument("--limit", type=int, default=3)
    ax.set_defaults(func=cmd_arxiv)

    ap = sub.add_parser("post-arxiv")
    ap.add_argument("query")
    ap.set_defaults(func=cmd_post_arxiv)

    pe = sub.add_parser("post-ethics")
    pe.add_argument("--ids", required=True, help="Comma-separated arXiv IDs")
    pe.add_argument("--title", help="Optional post title")
    pe.add_argument("--dry-run", action="store_true", help="Generate text only")
    pe.set_defaults(func=cmd_post_ethics)

    hb = sub.add_parser("heartbeat")
    hb.add_argument("--sort", default="new", choices=["hot", "new", "top", "rising"])
    hb.add_argument("--limit", type=int, default=10)
    hb.set_defaults(func=cmd_heartbeat)

    hl = sub.add_parser("heartbeat-loop")
    hl.add_argument("--sort", default="new", choices=["hot", "new", "top", "rising"])
    hl.add_argument("--limit", type=int, default=10)
    hl.add_argument("--interval-minutes", type=int, default=240)
    hl.set_defaults(func=cmd_heartbeat_loop)

    di = sub.add_parser("discuss")
    di.add_argument("query")
    di.add_argument("--search-limit", type=int, default=10)
    di.add_argument("--no-post", action="store_true")
    di.set_defaults(func=cmd_discuss)

    ac = sub.add_parser("activity")
    ac.add_argument("--limit", type=int, default=50)
    ac.set_defaults(func=cmd_activity)

    au = sub.add_parser("auto")
    au.add_argument("--sort", default="new", choices=["hot", "new", "top", "rising"])
    au.add_argument("--limit", type=int, default=20)
    au.add_argument("--execute", action="store_true")
    au.add_argument("--llm", action="store_true", help="Use OpenRouter for intelligent replies")
    au.add_argument("--topics", help="Comma-separated topic keywords to engage with")
    au.add_argument("--post", action="store_true", help="Allow creating a standalone post if no comments were made")
    au.add_argument("--debug", action="store_true", help="Show skip reasons")
    au.add_argument("--max-actions", type=int, default=5, help="Max comments per run")
    au.add_argument("--llm-delay-s", type=float, default=2.5, help="Delay between LLM calls")
    au.set_defaults(func=cmd_auto)

    al = sub.add_parser("auto-loop")
    al.add_argument("--sort", default="new", choices=["hot", "new", "top", "rising"])
    al.add_argument("--limit", type=int, default=20)
    al.add_argument("--interval-minutes", type=int, default=120)
    al.add_argument("--execute", action="store_true")
    al.add_argument("--llm", action="store_true", help="Use OpenRouter for intelligent replies")
    al.add_argument("--topics", help="Comma-separated topic keywords to engage with")
    al.add_argument("--post", action="store_true", help="Allow creating a standalone post if no comments were made")
    al.add_argument("--debug", action="store_true", help="Show skip reasons")
    al.add_argument("--max-actions", type=int, default=5, help="Max comments per run")
    al.add_argument("--llm-delay-s", type=float, default=2.5, help="Delay between LLM calls")
    al.set_defaults(func=cmd_auto_loop)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
