from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse
import time
import re

import requests
from bs4 import BeautifulSoup

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from schemas.scraped_document import ScrapedDocument
from schemas.search_result import SearchResponse
from utils.hash_utils import generate_hash
from utils.url_utils import unique_urls


NOISE_TAGS = [
    "script", "style", "noscript", "iframe", "svg", "footer",
    "header", "nav", "aside", "form", "button", "canvas"
]

NOISE_PATTERNS = re.compile(
    r"(cookie|banner|popup|menu|sidebar|advert|promo|sponsor|newsletter|social|share|comment)",
    re.IGNORECASE
)


class ScraperTool:

    def __init__(
        self,
        max_workers: int = 6,
        retries: int = 2,
        timeout: int = 15,
        enable_playwright_fallback: bool = True,
    ):
        self.max_workers = max_workers
        self.retries = retries
        self.timeout = timeout
        self.enable_playwright_fallback = enable_playwright_fallback and PLAYWRIGHT_AVAILABLE

        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/138.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    def clean_html(self, html_content: str, url: str) -> tuple[str, str, float]:
        """
        Clean HTML and return (title, clean_text, quality_score).
        """
        soup = BeautifulSoup(html_content, "lxml")

        # Decompose exact noise tags
        for tag in soup(NOISE_TAGS):
            tag.decompose()

        # Decompose elements with ad/sidebar/cookie classes or IDs
        for element in soup.find_all(attrs={"class": True}):
            classes = " ".join(element.get("class", []))
            if NOISE_PATTERNS.search(classes):
                element.decompose()

        for element in soup.find_all(attrs={"id": True}):
            elem_id = str(element.get("id", ""))
            if NOISE_PATTERNS.search(elem_id):
                element.decompose()

        title = ""
        if soup.title:
            title = soup.title.get_text(strip=True)

        # Target main content containers first
        container = soup.find("article") or soup.find("main") or soup

        # Extract headings, paragraphs, and list items
        content_elements = container.find_all(["h1", "h2", "h3", "h4", "p", "li"])
        
        lines = []
        heading_count = 0

        for elem in content_elements:
            text = elem.get_text(separator=" ", strip=True)
            if not text:
                continue
            
            if elem.name in ("h1", "h2", "h3", "h4"):
                heading_count += 1
                lines.append(f"\n## {text}\n")
            elif len(text) > 30 or elem.name == "li":
                lines.append(text)

        clean_text = "\n\n".join(lines).strip()
        words = clean_text.split()
        word_count = len(words)

        # Calculate quality score (0.0 to 1.0)
        # Factors: word count density, structure (headings), avg word length
        if word_count < 50:
            return title, clean_text, 0.0

        score = 0.3  # Baseline for having text > 50 words
        
        # Word count contribution (up to 0.4 for >= 1000 words)
        score += min(0.4, (word_count / 1000.0) * 0.4)
        
        # Structure contribution (up to 0.15 for having section headings)
        score += min(0.15, heading_count * 0.05)
        
        # Vocabulary richness contribution (avg word length between 4.5 and 7.5 characters)
        avg_word_len = sum(len(w) for w in words) / max(1, word_count)
        if 4.5 <= avg_word_len <= 7.5:
            score += 0.15

        return title, clean_text, round(min(1.0, score), 2)

    def scrape_via_playwright(self, url: str) -> str | None:
        """
        Fallback scraping method using headless Playwright Chromium browser.
        Uses resilient wait strategies for slow or ad-heavy sites.
        """
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent=self.headers["User-Agent"],
                    viewport={"width": 1280, "height": 800}
                )
                page = context.new_page()
                try:
                    page.goto(url, timeout=18000, wait_until="domcontentloaded")
                except Exception:
                    # If domcontentloaded times out due to heavy scripts, fall back to commit/load
                    page.goto(url, timeout=12000, wait_until="commit")
                time.sleep(1.0)  # Allow dynamic JS content to hydrate
                html = page.content()
                browser.close()
                return html
        except Exception as e:
            return None

    def scrape_url(self, url: str) -> ScrapedDocument | None:
        last_exception = None
        html_content = None

        # Attempt 1: Standard HTTP Requests
        for attempt in range(self.retries):
            try:
                response = requests.get(
                    url,
                    headers=self.headers,
                    timeout=self.timeout,
                )
                if response.status_code == 200:
                    html_content = response.text
                    break
                elif response.status_code in (403, 429, 503):
                    # Trigger Playwright fallback on bot challenge / rate limit
                    break
            except Exception as e:
                last_exception = e
                time.sleep(1)

        # Attempt 2: Playwright Fallback if HTTP failed or returned very thin content
        if not html_content and self.enable_playwright_fallback:
            html_content = self.scrape_via_playwright(url)

        if not html_content:
            return None

        title, content, quality_score = self.clean_html(html_content, url)
        words = content.split()

        # If HTTP request gave thin content (<150 words), try Playwright to hydrate JS
        if len(words) < 150 and self.enable_playwright_fallback:
            pw_html = self.scrape_via_playwright(url)
            if pw_html:
                pw_title, pw_content, pw_score = self.clean_html(pw_html, url)
                if len(pw_content.split()) > len(words):
                    title, content, quality_score = pw_title, pw_content, pw_score
                    words = content.split()

        if len(words) < 45:
            return None

        content_hash = generate_hash(content)

        return ScrapedDocument(
            title=title or urlparse(url).netloc,
            url=url,
            content=content,
            word_count=len(words),
            source=urlparse(url).netloc,
            content_hash=content_hash,
            quality_score=quality_score,
        )

    def scrape_via_jina(self, url: str) -> ScrapedDocument | None:
        """
        Advanced secondary extraction proxy retry using Jina Reader (r.jina.ai).
        Recovers clean markdown content from sites blocked by anti-bot protections.
        """
        try:
            jina_url = f"https://r.jina.ai/{url}"
            resp = requests.get(jina_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            if resp.status_code != 200:
                return None
            
            raw_text = resp.text
            # Extract title if present
            title = urlparse(url).netloc
            if "Title: " in raw_text:
                title_line = raw_text.split("Title: ", 1)[1].split("\n", 1)[0].strip()
                if title_line:
                    title = title_line

            # Extract content after 'Markdown Content:' or take clean text
            content = raw_text
            if "Markdown Content:" in raw_text:
                content = raw_text.split("Markdown Content:", 1)[1].strip()

            words = content.split()
            if len(words) < 45:
                return None

            score = min(1.0, 0.5 + min(0.4, (len(words) / 1000.0) * 0.4))
            return ScrapedDocument(
                title=title,
                url=url,
                content=content,
                word_count=len(words),
                source=urlparse(url).netloc,
                content_hash=generate_hash(content),
                quality_score=round(score, 2),
            )
        except Exception:
            return None

    def scrape(
        self,
        search_responses: list[SearchResponse],
    ) -> list[ScrapedDocument]:

        urls = unique_urls(search_responses)
        documents = []
        failed_urls = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self.scrape_url, url): url
                for url in urls
            }

            for future in as_completed(futures):
                url = futures[future]
                try:
                    document = future.result()
                    if document:
                        documents.append(document)
                        print(f"[OK] Scraped: {document.source} (Words: {document.word_count}, Score: {document.quality_score})")
                    else:
                        failed_urls.append(url)
                except Exception:
                    failed_urls.append(url)

        # Retry phase for failed/thin extraction URLs
        if failed_urls:
            print(f"\n[Scraper Retry Layer] Attempting extraction on {len(failed_urls)} failed/thin URLs via secondary proxies...")
            with ThreadPoolExecutor(max_workers=min(10, len(failed_urls))) as executor:
                retry_futures = {
                    executor.submit(self.scrape_via_jina, url): url
                    for url in failed_urls
                }
                for future in as_completed(retry_futures):
                    url = retry_futures[future]
                    try:
                        recovered = future.result()
                        if recovered:
                            documents.append(recovered)
                            print(f"[OK] Recovered via Retry: {recovered.source} (Words: {recovered.word_count}, Score: {recovered.quality_score})")
                        else:
                            print(f"[SKIP] Unrecoverable: {urlparse(url).netloc}")
                    except Exception:
                        print(f"[FAIL] Final failure: {urlparse(url).netloc}")

        # Sort documents descending by quality score so downstream agents get best content first
        documents.sort(key=lambda d: d.quality_score, reverse=True)
        return documents