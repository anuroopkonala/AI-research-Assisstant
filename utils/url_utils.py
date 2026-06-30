from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
from collections import defaultdict
from schemas.search_result import SearchResponse, SearchResult


TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "gclid", "fbclid", "msclkid", "mc_cid", "mc_eid"
}


def normalize_url(url: str) -> str:
    """
    Normalize a URL by:
    1. Converting scheme to lowercase https
    2. Stripping www. prefix from domain
    3. Stripping fragments (#section)
    4. Removing tracking query parameters (utm_*, gclid, etc.)
    5. Stripping trailing slashes from path
    """
    try:
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return ""

        scheme = "https"
        
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
            
        path = parsed.path
        if len(path) > 1 and path.endswith("/"):
            path = path[:-1]
            
        # Filter out tracking params
        query_params = parse_qsl(parsed.query, keep_blank_values=True)
        filtered_params = sorted(
            [(k, v) for k, v in query_params if k.lower() not in TRACKING_PARAMS]
        )
        query = urlencode(filtered_params)
        
        return urlunparse((scheme, netloc, path, parsed.params, query, ""))
    except Exception:
        return url.strip()


def rank_search_results(responses: list[SearchResponse]) -> list[SearchResult]:
    """
    Aggregate search results across multiple queries and rank them using
    Reciprocal Rank Fusion (RRF). Results appearing in multiple search queries
    or at higher ranks get higher scores.
    """
    url_to_result = {}
    url_scores = defaultdict(float)
    k = 60.0  # Standard RRF smoothing constant

    for response in responses:
        for result in response.results:
            norm_url = normalize_url(result.url)
            if not norm_url:
                continue
            # RRF formula: score += 1 / (k + rank)
            url_scores[norm_url] += 1.0 / (k + max(1, result.rank))
            
            if norm_url not in url_to_result:
                # Store a copy with normalized URL
                url_to_result[norm_url] = SearchResult(
                    title=result.title,
                    url=norm_url,
                    snippet=result.snippet,
                    source=result.source,
                    rank=result.rank
                )
            else:
                # Combine snippets if this query returned additional snippet context
                existing = url_to_result[norm_url]
                if result.snippet and result.snippet not in existing.snippet:
                    existing.snippet = f"{existing.snippet} | {result.snippet}"

    # Sort results descending by RRF score
    sorted_urls = sorted(url_scores.keys(), key=lambda u: url_scores[u], reverse=True)
    return [url_to_result[u] for u in sorted_urls]


def unique_urls(responses: list[SearchResponse]) -> list[str]:
    """
    Return a list of unique, normalized URLs sorted by RRF ranking priority.
    """
    ranked_results = rank_search_results(responses)
    return [res.url for res in ranked_results]