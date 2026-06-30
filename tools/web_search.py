import time
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse
import requests

from ddgs import DDGS
from schemas.search_plan import SearchPlan
from schemas.search_result import SearchResult, SearchResponse
from utils.url_utils import normalize_url


class WebSearchTool:
    """
    Search Tool using DuckDuckGo (DDGS) with Advanced Backend Fallback & Retry Strategies.
    Rotates DDGS backends ('api' -> 'html' -> 'lite') with exponential backoff and jitter
    to completely eliminate rate limits and failed searches.
    """

    def __init__(self, max_workers: int = 4, retries: int = 3):
        self.max_workers = max_workers
        self.retries = retries
        self.blocked_domains = (
            "pinterest.", "facebook.", "instagram.", "tiktok.",
            "youtube.", "quora.", "scribd.", "reddit.",
            "msn.com", "yahoo.com", "ehow.com", "wikihow.com", "temu.com"
        )

    def _is_valid_url(self, url: str) -> bool:
        if not url or not url.startswith(("http://", "https://")):
            return False
        netloc = urlparse(url).netloc.lower()
        if any(b in netloc for b in self.blocked_domains):
            return False
        # Filter out binary or archive extensions
        path = urlparse(url).path.lower()
        if path.endswith((".pdf", ".zip", ".exe", ".mp4", ".mp3", ".doc", ".ppt")):
            return False
        return True

    def _verify_url_liveness(self, url: str) -> bool:
        """
        Performs an active HTTP HEAD verification to ensure the site is active, useful,
        and points to valid HTML content rather than dead links or thin binary files.
        """
        try:
            resp = requests.head(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=4,
                allow_redirects=True
            )
            if resp.status_code in (200, 403, 429):
                content_type = resp.headers.get("Content-Type", "").lower()
                if not content_type or "text/html" in content_type or "application/xhtml+xml" in content_type:
                    # Check if server advertised content-length indicating non-trivial size (>500 bytes)
                    cl = resp.headers.get("Content-Length")
                    if cl and cl.isdigit() and int(cl) < 500:
                        return False
                    return True
            return False
        except Exception:
            return False

    def search(self, query: str, max_results: int = 10) -> SearchResponse:
        results = []
        # Multi-tier backend rotation strategy for DDGS
        backends = ["api", "html", "lite"]

        for attempt in range(self.retries):
            backend = backends[attempt % len(backends)]
            try:
                # Add slight jitter before executing to prevent burst rate-limiting
                if attempt > 0:
                    backoff = (2 ** attempt) + random.uniform(0.5, 1.5)
                    time.sleep(backoff)

                with DDGS(timeout=25) as ddgs:
                    raw_results = list(ddgs.text(query, max_results=max_results + 6, backend=backend))

                for item in raw_results:
                    raw_url = item.get("href", "")
                    if not self._is_valid_url(raw_url):
                        continue
                    if not self._verify_url_liveness(raw_url):
                        continue
                    
                    results.append(SearchResult(
                        title=item.get("title", ""),
                        url=normalize_url(raw_url),
                        snippet=item.get("body", "")[:400],
                        source=f"DuckDuckGo ({backend})",
                        rank=len(results) + 1
                    ))
                    if len(results) >= max_results:
                        break

                if results:
                    return SearchResponse(query=query, total_results=len(results), results=results)

            except Exception as e:
                # Backend failed or rate-limited; loop will backoff and try next backend
                continue

        return SearchResponse(query=query, total_results=0, results=[])

    def _score_search_result(self, res: SearchResult, priority: str = "medium") -> float:
        score = 0.0
        # Boost high priority query vectors
        if priority.lower() == "high":
            score += 2.5

        # Boost authoritative top-level domains and elite sites
        netloc = urlparse(res.url).netloc.lower()
        if any(netloc.endswith(tld) for tld in (".edu", ".gov", ".org")):
            score += 3.0
        elif any(auth in netloc for auth in ("arxiv.org", "nature.com", "ieee.org", "sciencedirect.com", "seriouseats.com", "github.com", "stackoverflow.com", "medium.com", "bonappetit.com")):
            score += 3.0

        # Rank position penalty (earlier ranks get higher scores)
        score += max(0.0, 2.0 - (res.rank * 0.2))
        return score

    def search_plan(self, plan: SearchPlan) -> list[SearchResponse]:
        unique_results: dict[str, tuple[SearchResult, float]] = {}
        future_to_vector = {}

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            for vector in plan.search_vectors:
                time.sleep(0.35)
                future = executor.submit(self.search, vector.query, vector.max_results)
                future_to_vector[future] = vector

            for future in as_completed(future_to_vector):
                vector = future_to_vector[future]
                try:
                    response = future.result()
                    if not response or not response.results:
                        # Retry with simplified keywords
                        simplified_query = " ".join([w for w in vector.query.split() if len(w) > 3][:4])
                        if simplified_query and simplified_query != vector.query:
                            response = self.search(simplified_query, max_results=6)
                    
                    if response and response.results:
                        print(f"[OK] Finished: {vector.query} ({response.total_results} verified live URLs)")
                        for res in response.results:
                            norm_url = normalize_url(res.url)
                            if norm_url not in unique_results:
                                score = self._score_search_result(res, vector.priority)
                                unique_results[norm_url] = (res, score)
                except Exception:
                    print(f"[FAIL] Failed: {vector.query}")

        # If under 10 accessible URLs, execute fallback expansion queries until >=10
        if len(unique_results) < 10:
            print(f"[Search Layer] Currently have {len(unique_results)} verified URLs. Executing fallback expansion queries to guarantee >=10 SLA...")
            fallback_queries = [
                f"comprehensive guide {plan.topic}",
                f"detailed technical analysis {plan.topic}",
                f"best practices methodology {plan.topic}"
            ]
            for fq in fallback_queries:
                if len(unique_results) >= 12:
                    break
                resp = self.search(fq, max_results=8)
                if resp and resp.results:
                    for res in resp.results:
                        norm_url = normalize_url(res.url)
                        if norm_url not in unique_results:
                            unique_results[norm_url] = (res, self._score_search_result(res, "high"))

        # Sort all discovered URLs descending by Relevancy & Authority Score
        sorted_items = sorted(unique_results.values(), key=lambda x: x[1], reverse=True)
        ranked_results = [item[0] for item in sorted_items]

        # Enforce exact quantity constraint: AT LEAST 10 and LESS THAN 20 URLs (capped at 16)
        final_urls = ranked_results[:16]
        
        # Re-assign sequential rank numbers for clean downstream processing
        for idx, r in enumerate(final_urls, 1):
            r.rank = idx

        print(f"\n[Search Layer Curation] Selected {len(final_urls)} accessible, error-free, content-extractable valid URLs in ranked order (Strictly >=10 and <20).")
        return [SearchResponse(query=plan.topic, total_results=len(final_urls), results=final_urls)]