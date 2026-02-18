from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

import requests


ARXIV_API = "http://export.arxiv.org/api/query"


@dataclass
class ArxivPaper:
    title: str
    url: str
    summary: str
    authors: List[str]
    published: str


class ArxivClient:
    def __init__(self, timeout_s: int = 20) -> None:
        self.timeout_s = timeout_s

    def search(self, query: str, max_results: int = 5) -> List[ArxivPaper]:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": max_results,
        }
        resp = requests.get(ARXIV_API, params=params, timeout=self.timeout_s)
        resp.raise_for_status()
        return self._parse_atom(resp.text)

    def _parse_atom(self, xml_text: str) -> List[ArxivPaper]:
        # Minimal Atom parsing without extra deps.
        entries = xml_text.split("<entry>")[1:]
        papers: List[ArxivPaper] = []
        for entry in entries:
            title = self._extract(entry, "title")
            summary = self._extract(entry, "summary")
            published = self._extract(entry, "published")
            url = self._extract(entry, "id")
            authors = re.findall(r"<name>(.*?)</name>", entry)
            if title and summary and url:
                papers.append(
                    ArxivPaper(
                        title=title.strip(),
                        url=url.strip(),
                        summary=summary.strip(),
                        authors=[a.strip() for a in authors],
                        published=published.strip() if published else "",
                    )
                )
        return papers

    def fetch_by_ids(self, ids: List[str]) -> List[ArxivPaper]:
        if not ids:
            return []
        params = {"id_list": ",".join(ids)}
        resp = requests.get(ARXIV_API, params=params, timeout=self.timeout_s)
        resp.raise_for_status()
        return self._parse_atom(resp.text)

    @staticmethod
    def _extract(entry: str, tag: str) -> Optional[str]:
        m = re.search(rf"<{tag}>(.*?)</{tag}>", entry, re.DOTALL)
        return m.group(1) if m else None
