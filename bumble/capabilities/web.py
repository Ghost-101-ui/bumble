"""web.* — search and read the internet (vision §9 extended).

Keyless by default: web.search scrapes DuckDuckGo's HTML endpoint, web.fetch
returns a page's readable text. If the scrape ever breaks, set a real search
API later — same provider-independent spirit as the LLM adapter.
ponytail: HTML scrape is fragile by nature; web.fetch is the robust primitive.
Upgrade path: pluggable search API (Tavily/Brave) behind a config key.
"""
import re
import json
import urllib.parse
import urllib.request
from html.parser import HTMLParser

from ..registry import capability
from ..permissions import SAFE

_UA = {"User-Agent": "Mozilla/5.0 (compatible; Bumble/0.1)"}


def _get(url, data=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


@capability(
    "web.search",
    "Search the web (DuckDuckGo) and return top results: title, URL, snippet. "
    "Use before answering questions about current or unknown facts.",
    params={"query": {"type": "string"},
            "max_results": {"type": "integer", "description": "default 5"}},
    required=["query"], risk=SAFE, category="web",
)
def search(query, max_results=5):
    try:
        html = _get("https://html.duckduckgo.com/html/",
                    data=urllib.parse.urlencode({"q": query}).encode())
    except Exception as e:
        return f"Search failed: {e}"
    results = _parse_ddg(html)[:max_results]
    if not results:
        results = _ddg_instant(query)[:max_results]   # keyless JSON fallback
    if not results:
        return ("No results parsed — the search backend markup may have changed. "
                "Try web.fetch on a specific URL instead.")
    return "\n\n".join(
        f"{i+1}. {r['title']}\n   {r['url']}\n   {r['snippet']}"
        for i, r in enumerate(results)
    )


@capability(
    "web.fetch", "Fetch a web page and return its readable text (tags stripped).",
    params={"url": {"type": "string"}}, required=["url"], risk=SAFE, category="web",
)
def fetch(url):
    try:
        html = _get(url)
    except Exception as e:
        return f"Fetch failed: {e}"
    return _readable(html)


# -- parsing (pure, unit-tested offline) -------------------------------------

def _ddg_instant(query):
    """Fallback backend: DuckDuckGo's Instant Answer API. A markup-free JSON
    endpoint that survives HTML changes — returns an abstract + related links
    for entity/definition queries when the scrape comes up empty. Still keyless.
    ponytail: limited to what IA covers; real general-search quality needs a
    keyed provider (Brave/Tavily) — wire one behind a config key if this isn't enough."""
    url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode(
        {"q": query, "format": "json", "no_html": 1, "no_redirect": 1})
    try:
        return _parse_instant(json.loads(_get(url)))
    except Exception:
        return []


def _parse_instant(data):
    out = []
    if data.get("AbstractText"):
        out.append({"title": data.get("Heading") or "Summary",
                    "url": data.get("AbstractURL", ""),
                    "snippet": data["AbstractText"]})
    for entry in data.get("RelatedTopics", []):
        for it in entry.get("Topics", [entry]):   # some entries nest under a category
            if it.get("FirstURL") and it.get("Text"):
                out.append({"title": it["Text"].split(" - ")[0],
                            "url": it["FirstURL"], "snippet": it["Text"]})
    return out


def _decode_uddg(href):
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    params = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
    return params.get("uddg", [href])[0]


class _DDGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results, self._cap, self._href, self._buf = [], None, None, []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        d = dict(attrs)
        cls = d.get("class", "") or ""
        if "result__a" in cls:
            self._cap, self._href, self._buf = "title", d.get("href"), []
        elif "result__snippet" in cls:
            self._cap, self._buf = "snippet", []

    def handle_data(self, data):
        if self._cap:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag != "a" or not self._cap:
            return
        text = "".join(self._buf).strip()
        if self._cap == "title":
            self.results.append({"title": text, "url": _decode_uddg(self._href), "snippet": ""})
        elif self._cap == "snippet" and self.results:
            self.results[-1]["snippet"] = text
        self._cap = None


def _parse_ddg(html):
    p = _DDGParser()
    p.feed(html)
    return [r for r in p.results if r["title"]]


class _TextExtractor(HTMLParser):
    _BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "section", "article"}

    def __init__(self):
        super().__init__()
        self.skip, self.parts = 0, []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


def _readable(html, limit=6000):
    p = _TextExtractor()
    p.feed(html)
    text = " ".join(p.parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return (text[:limit] + "\n…[truncated]") if len(text) > limit else (text or "(no text)")
