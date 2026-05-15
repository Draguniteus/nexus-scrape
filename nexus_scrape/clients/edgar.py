"""SEC EDGAR API client — U.S. public company filings (no auth, 10 req/sec)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class EdgarClient(RateLimitedClient):
    """https://www.sec.gov/edgar/sec-api-documentation — U.S. public company filings."""

    BASE_URL = "https://efts.sec.gov/LATEST"
    SUBMISSIONS_URL = "https://data.sec.gov"
    AUTH_TYPE = "none"

    def _build_headers(self) -> dict[str, str]:
        return {
            "User-Agent": "NexusScrape/1.0 (contact@nexus.local)",
            "Accept": "application/json",
        }

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=10, burst=10, key_prefix="edgar")

    async def search_company(self, ticker: str | None = None, name: str | None = None) -> EntityStub | None:
        """Search for a company by ticker symbol or name using the SEC's search-index endpoint."""
        params = {}
        if ticker:
            params["ticker"] = ticker
        if name:
            params["q"] = name
        data = await self.get("/search-index", params=params)

        hits = data.get("hits", {}).get("hits", [])
        if not hits:
            return None

        # Parse the first matching filing's display name + CIK
        first = hits[0].get("_source", {})
        display_names = first.get("display_names", [])
        ciks = first.get("ciks", [])

        if not display_names:
            return None

        # display_name format: "Company Name  (TICKER)  (CIK 0000000000)"
        full = display_names[0]
        company_name = full.split("  (")[0].strip()

        return EntityStub(
            type=EntityType.COMPANY,
            name=company_name,
            source_id=ciks[0] if ciks else "",
            properties={
                "ticker": ticker or (full.split("(CIK")[0].split("(")[-1] if "(" in full else ""),
                "forms": first.get("root_forms", []),
                "file_date": first.get("file_date", ""),
            },
            source="edgar",
        )

    async def get_filings(self, cik: str, limit: int = 10) -> list[dict[str, Any]]:
        """Get recent filings for a company via data.sec.gov submissions JSON.

        The submissions JSON has 'filings' -> 'recent' where each field
        (form, filingDate, etc.) is a parallel list. We zip them together.
        """
        cik_padded = cik.zfill(10)
        data = await self.get_submissions(cik_padded)
        recent = data.get("filings", {}).get("recent", {})
        if not recent:
            return []
        # Each field in 'recent' is a parallel list — zip them into records
        forms = recent.get("form", [])[:limit]
        dates = recent.get("filingDate", [])[:limit]
        return [
            {"form": f, "filing_date": d}
            for f, d in zip(forms, dates)
        ]

    async def get_company_details(self, cik: str) -> dict[str, Any]:
        """Get company detail information from submissions JSON."""
        cik_padded = cik.zfill(10)
        data = await self.get_submissions(cik_padded)
        return {
            "name": data.get("name", ""),
            "cik": data.get("cik", ""),
            "tickers": data.get("tickers", []),
            "state_of_incorporation": data.get("stateOfIncorporation", ""),
        }

    async def get_beneficial_ownership(
        self, cik: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Get Form 4 beneficial ownership reports from submissions JSON.

        SEC stores all filing data as parallel arrays under 'filings.recent'.
        To get Form 4 filings we must filter the 'form' array by "4" and
        pick the corresponding values from all other parallel arrays at
        the same indices.
        """
        cik_padded = cik.zfill(10)
        data = await self.get_submissions(cik_padded)
        recent = data.get("filings", {}).get("recent", {})
        if not recent:
            return []
        forms = recent.get("form", [])
        accession_numbers = recent.get("accessionNumber", [])
        filing_dates = recent.get("filingDate", [])
        # Filter to Form 4 only
        result = [
            {
                "form": forms[i],
                "accession_number": accession_numbers[i] if i < len(accession_numbers) else "",
                "filing_date": filing_dates[i] if i < len(filing_dates) else "",
            }
            for i, f in enumerate(forms)
            if f == "4"
        ]
        return result[:limit]

    async def get_financial_statements(self, cik: str) -> list[dict[str, Any]]:
        """Get financial statements from 10-K/10-Q."""
        cik_padded = cik.zfill(10)
        data = await self.get_submissions(cik_padded)
        return data.get("filings", {}).get("recent", {}).get("financials", [])

    async def get_submissions(self, cik_padded: str) -> dict[str, Any]:
        """Fetch company submissions JSON from data.sec.gov (requires no User-Agent but better headers)."""
        import aiohttp
        if not hasattr(self, "_edgar_session") or self._edgar_session is None or self._edgar_session.closed:
            self._edgar_session = aiohttp.ClientSession()
        url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"
        headers = {
            "User-Agent": "NexusScrape/1.0 (contact@nexus.local)",
            "Accept": "application/json",
        }
        async with self._edgar_session.get(url, headers=headers) as resp:
            resp.raise_for_status()
            return await resp.json()
