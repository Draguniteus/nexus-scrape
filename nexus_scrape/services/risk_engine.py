"""Risk scoring engine — OFAC sanctions, PEP screening, CoI detection, adverse media."""

from __future__ import annotations

import logging
from typing import Any

from nexus_scrape.clients.opensanctions import OpenSanctionsClient
from nexus_scrape.services.local_sdn_scanner import LocalSanctionsScanner, screen_locally
from nexus_scrape.clients.sanctions import CastellumClient, DilisenseClient
from nexus_scrape.models import Entity, RiskFactor, RiskScore, RiskSignal

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Risk scoring weights
# ─────────────────────────────────────────────────────────────────────────────

WEIGHTS = {
    RiskSignal.OFAC_SANCTIONS: 40.0,
    RiskSignal.EU_SANCTIONS: 35.0,
    RiskSignal.UN_SANCTIONS: 35.0,
    RiskSignal.UK_SANCTIONS: 35.0,
    RiskSignal.PEP: 25.0,
    RiskSignal.ADVERSE_MEDIA: 15.0,
    RiskSignal.CRIMINAL: 20.0,
    RiskSignal.LEGAL_DISPUTE: 10.0,
    RiskSignal.HIGH_RISK_INDUSTRY: 10.0,
    RiskSignal.GOVT_ROLE: 10.0,
    RiskSignal.CONFLICT_OF_INTEREST: 30.0,
    RiskSignal.UNVERIFIABLE: 5.0,
}

HIGH_RISK_INDUSTRIES = {
    "gambling", "casino", "cryptocurrency exchange", "crypto mixing",
    "money service", "shell company", "offshore", "trust",
}


class RiskEngine:
    """Compute risk scores for entities using multi-source sanctions + adverse media screening."""

    def __init__(
        self,
        opensanctions_client: OpenSanctionsClient | None = None,
        castellum_client: CastellumClient | None = None,
        dilisense_client: DilisenseClient | None = None,
        news_service: "NewsService | None" = None,
    ):
        self._opensanctions = opensanctions_client
        self._castellum = castellum_client
        self._dilisense = dilisense_client
        self._news = news_service

    async def score_entity(
        self,
        entity: Entity,
        legal_disputes: int = 0,
        govt_contracts: list[str] | None = None,
        board_positions: list[str] | None = None,
        adverse_media_articles: int = 0,
    ) -> RiskScore:
        """Compute overall risk score (0-100) for an entity.

        Mandatory: every PERSON and COMPANY must get OpenSanctions screening.
        """
        factors: list[RiskFactor] = []
        signals: set[RiskSignal] = set()
        score = 0.0

        # ── Mandatory sanctions/PEP screening ──────────────────────────────
        if entity.type.value in ("PERSON", "COMPANY"):
            sanctions_result = await self._screen_sanctions(entity.name)
            if sanctions_result.get("sanctioned"):
                signals.add(RiskSignal.OFAC_SANCTIONS)
                factors.append(RiskFactor(
                    signal=RiskSignal.OFAC_SANCTIONS,
                    weight=WEIGHTS[RiskSignal.OFAC_SANCTIONS],
                    description="Matched OFAC sanctions list",
                    source=sanctions_result.get("source", "opensanctions"),
                    raw_value=sanctions_result,
                ))
                score += WEIGHTS[RiskSignal.OFAC_SANCTIONS]

            if sanctions_result.get("pep"):
                signals.add(RiskSignal.PEP)
                factors.append(RiskFactor(
                    signal=RiskSignal.PEP,
                    weight=WEIGHTS[RiskSignal.PEP],
                    description="Politically Exposed Person",
                    source=sanctions_result.get("source", "opensanctions"),
                    raw_value=sanctions_result,
                ))
                score += WEIGHTS[RiskSignal.PEP]

        # ── Adverse media ────────────────────────────────────────────────
        if adverse_media_articles > 0:
            signals.add(RiskSignal.ADVERSE_MEDIA)
            factors.append(RiskFactor(
                signal=RiskSignal.ADVERSE_MEDIA,
                weight=WEIGHTS[RiskSignal.ADVERSE_MEDIA],
                description=f"{adverse_media_articles} adverse media articles found",
                source="news_api",
            ))
            score += WEIGHTS[RiskSignal.ADVERSE_MEDIA]

        # ── Legal disputes ───────────────────────────────────────────────
        if legal_disputes > 3:
            signals.add(RiskSignal.LEGAL_DISPUTE)
            factors.append(RiskFactor(
                signal=RiskSignal.LEGAL_DISPUTE,
                weight=WEIGHTS[RiskSignal.LEGAL_DISPUTE],
                description=f"{legal_disputes} legal disputes on record",
                source="courtlistener",
            ))
            score += WEIGHTS[RiskSignal.LEGAL_DISPUTE]

        # ── High-risk industry ────────────────────────────────────────────
        industry = entity.properties.get("industry", "").lower()
        if any(hri.lower() in industry for hri in HIGH_RISK_INDUSTRIES):
            signals.add(RiskSignal.HIGH_RISK_INDUSTRY)
            factors.append(RiskFactor(
                signal=RiskSignal.HIGH_RISK_INDUSTRY,
                weight=WEIGHTS[RiskSignal.HIGH_RISK_INDUSTRY],
                description=f"High-risk industry: {industry}",
            ))
            score += WEIGHTS[RiskSignal.HIGH_RISK_INDUSTRY]

        # ── Government role ─────────────────────────────────────────────
        if entity.properties.get("govt_role") or entity.properties.get("public_office"):
            signals.add(RiskSignal.GOVT_ROLE)
            factors.append(RiskFactor(
                signal=RiskSignal.GOVT_ROLE,
                weight=WEIGHTS[RiskSignal.GOVT_ROLE],
                description="Government or public office holder",
                source="fec",
            ))
            score += WEIGHTS[RiskSignal.GOVT_ROLE]

        # ── Conflict of Interest ─────────────────────────────────────────
        coi = False
        coi_details: str | None = None
        if govt_contracts and board_positions:
            # Person has government contracts AND board positions = CoI
            if len(board_positions) > 0:
                coi = True
                coi_details = (
                    f"Person holds {len(board_positions)} board positions "
                    f"while having {len(govt_contracts)} government contracts"
                )
        if coi:
            signals.add(RiskSignal.CONFLICT_OF_INTEREST)
            factors.append(RiskFactor(
                signal=RiskSignal.CONFLICT_OF_INTEREST,
                weight=WEIGHTS[RiskSignal.CONFLICT_OF_INTEREST],
                description=coi_details or "Conflict of interest detected",
            ))
            score += WEIGHTS[RiskSignal.CONFLICT_OF_INTEREST]

        # ── Unverifiable ─────────────────────────────────────────────────
        if entity.confidence < 0.5 and score == 0:
            signals.add(RiskSignal.UNVERIFIABLE)
            factors.append(RiskFactor(
                signal=RiskSignal.UNVERIFIABLE,
                weight=WEIGHTS[RiskSignal.UNVERIFIABLE],
                description="Low confidence — unable to verify records",
            ))
            score += WEIGHTS[RiskSignal.UNVERIFIABLE]

        # ── Compute confidence ─────────────────────────────────────────────
        total_weight = sum(f.weight for f in factors)
        confidence = min(1.0, len(factors) / 5) if factors else 0.0

        # ── News search (adverse media + breaking news) ─────────────────────
        news_articles: list[dict[str, Any]] = []
        if self._news and entity.type.value in ("PERSON", "COMPANY"):
            try:
                news_articles = await self._news.search_entity_news(entity.name, max_results=10)
                if news_articles:
                    signals.add(RiskSignal.ADVERSE_MEDIA)
                    factors.append(RiskFactor(
                        signal=RiskSignal.ADVERSE_MEDIA,
                        weight=WEIGHTS[RiskSignal.ADVERSE_MEDIA],
                        description=f"{len(news_articles)} recent news articles found",
                        source="news_aggregation",
                    ))
                    score += WEIGHTS[RiskSignal.ADVERSE_MEDIA]
            except Exception as e:
                logger.warning(f"News search failed for {entity.name}: {e}")

        return RiskScore(
            entity_id=entity.id,
            overall_score=min(100.0, score),
            confidence=confidence,
            factors=factors,
            conflict_of_interest=coi,
            conflict_details=coi_details,
            news_articles=news_articles,
        )

    async def _screen_sanctions(self, name: str) -> dict[str, Any]:
        """Screen name against OpenSanctions (mandatory post-process)."""
        result = {
            "sanctioned": False,
            "pep": False,
            "source": None,
            "raw": {},
        }
        if self._opensanctions:
            try:
                matches = await self._opensanctions.screen_entity(name)
                if matches:
                    # Check schema field for sanction/PEP classification
                    result["sanctioned"] = any(
                        "sanction" in (m.get("schema") or "").lower() or
                        len(m.get("sanctions", [])) > 0
                        for m in matches
                    )
                    result["pep"] = any(m.get("pep", False) for m in matches)
                    result["raw"] = matches
                    result["source"] = "opensanctions"
            except Exception as e:
                logger.warning(f"OpenSanctions screening failed: {e}")

        # Castellum secondary screening
        if self._castellum and not result["sanctioned"]:
            try:
                matches = await self._castellum.search_entity(name)
                if matches:
                    result["sanctioned"] = True
                    result["source"] = "castellum"
            except Exception as e:
                logger.warning(f"Castellum screening failed: {e}")

        # Dilisense tertiary screening
        if self._dilisense and not result["sanctioned"]:
            try:
                data = await self._dilisense.screen_name(name)
                if data.get("match"):
                    result["sanctioned"] = True
                    result["source"] = "dilisense"
            except Exception as e:
                logger.warning(f"Dilisense screening failed: {e}")

        # Local SDN fallback — Treasury's public OFAC SDN CSV (no API key needed)
        if not result["sanctioned"]:
            try:
                local_result = await screen_locally(name)
                if local_result.get("sanctioned"):
                    result["sanctioned"] = True
                    result["source"] = "ofac_sdn_local"
                    result["raw"] = local_result.get("matched_entry", {})
                    result["match_score"] = local_result.get("match_score", 0.0)
            except Exception as e:
                logger.warning(f"Local SDN screening failed: {e}")

        return result

    def compute_conflict_of_interest(
        self,
        person_name: str,
        board_positions: list[dict[str, Any]],
        govt_contracts: list[dict[str, Any]],
    ) -> tuple[bool, str | None]:
        """Detect CoI: person on board of competing companies while having govt ties."""
        if not govt_contracts or not board_positions:
            return False, None

        coi = True
        details = (
            f"{person_name} sits on board of {len(board_positions)} company(ies) "
            f"and has {len(govt_contracts)} government contract(s)"
        )
        return coi, details
