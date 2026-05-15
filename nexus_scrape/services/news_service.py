"""News aggregation service — queries 4 news APIs and returns deduplicated results."""

from __future__ import annotations

import logging
from typing import Any

from nexus_scrape.clients.news_api import NewsAPIClient
from nexus_scrape.clients.gnews import GNewsClient
from nexus_scrape.clients.newscatcher import NewsCatcherClient
from nexus_scrape.clients.newsdata import NewsDataClient
from nexus_scrape.core.config import get_settings

logger = logging.getLogger(__name__)


class NewsService:
    """Aggregate news from 4 free APIs with deduplication.

    Priority order: NewsAPI (US headlines), GNews (worldwide), NewsCatcher (deep),
    NewsData (backup). Each returns a list of article dicts with title, url,
    published_at, source, description.
    """

    def __init__(
        self,
        news_api_key: str | None = None,
        gnews_key: str | None = None,
        newscatcher_key: str | None = None,
        newsdata_key: str | None = None,
    ):
        settings = get_settings()
        self._news_api = NewsAPIClient(news_api_key or settings.NEWS_API_KEY)
        self._gnews = GNewsClient(gnews_key or settings.GNEWS_API_KEY)
        self._newscatcher = NewsCatcherClient(newscatcher_key or settings.NEWSCATCHER_API_KEY)
        self._newsdata = NewsDataClient(newsdata_key or settings.NEWSDATA_API_KEY)

    async def search_entity_news(
        self,
        entity_name: str,
        max_results: int = 10,
    ) -> list[dict[str, Any]]:
        """Search all 4 news sources for an entity name and return deduplicated articles.

        Returns articles sorted by recency, deduped by URL similarity.
        """
        all_articles: list[dict[str, Any]] = []

        # Fan out to all 4 sources concurrently
        import asyncio

        # Clean entity name for sources that don't support special chars
        clean_name = entity_name.replace(",", " ").replace("  ", " ").strip()

        try:
            results = await asyncio.gather(
                self._news_api.search_news(query=entity_name, page_size=max_results),
                self._gnews.search(query=clean_name, max_results=max_results),
                self._newscatcher.search(query=entity_name, max_results=max_results),
                self._newsdata.search_news(query=clean_name, max_results=max_results),
                return_exceptions=True,
            )
        except Exception as e:
            logger.warning(f"News aggregation failed: {e}")
            return []

        for source_name, articles in zip(
            ["newsapi", "gnews", "newscatcher", "newsdata"],
            results,
        ):
            if isinstance(articles, Exception):
                # Log 429s specifically so we can see rate limit hits
                if hasattr(articles, "status") and getattr(articles, "status", 0) == 429:
                    logger.warning(f"{source_name} rate limited (429)")
                elif hasattr(articles, "status"):
                    logger.warning(f"{source_name} failed with {articles.status}: {articles}")
                else:
                    logger.warning(f"{source_name} failed: {articles}")
                continue
            for article in articles:
                article["news_source"] = source_name
                all_articles.append(article)

        # Deduplicate by URL domain + title similarity
        deduped = self._deduplicate(all_articles)
        return sorted(deduped, key=lambda a: a.get("publishedAt", a.get("pubDate", "")) or "", reverse=True)[:max_results]

    async def get_latest_headlines(
        self,
        country: str = "us",
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Get latest headlines for a country from all sources."""
        import asyncio

        try:
            results = await asyncio.gather(
                self._news_api.top_headlines(country=country, page_size=max_results),
                self._gnews.top_headlines(country=country, max_results=max_results),
                self._newscatcher.latest_articles(countries=country.upper(), max_results=max_results),
                self._newsdata.latest_news(country=country, max_results=max_results),
                return_exceptions=True,
            )
        except Exception as e:
            logger.warning(f"Headlines aggregation failed: {e}")
            return []

        all_articles = []
        for source_name, articles in zip(
            ["newsapi", "gnews", "newscatcher", "newsdata"],
            results,
        ):
            if isinstance(articles, Exception):
                continue
            for article in articles:
                article["news_source"] = source_name
                all_articles.append(article)

        deduped = self._deduplicate(all_articles)
        return sorted(deduped, key=lambda a: a.get("publishedAt", a.get("pubDate", "")) or "", reverse=True)[:max_results]

    def _deduplicate(self, articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Deduplicate articles by URL domain + title fingerprint."""
        seen: set[tuple[str, str]] = set()
        result = []
        for a in articles:
            url = a.get("url", "") or ""
            title = (a.get("title", "") or "").lower()[:80]
            key = (url.split("//")[-1].split("/")[0], title)
            if key not in seen:
                seen.add(key)
                result.append(a)
        return result

    async def close(self) -> None:
        """Close all news client sessions."""
        await self._news_api.close()
        await self._gnews.close()
        await self._newscatcher.close()
        await self._newsdata.close()