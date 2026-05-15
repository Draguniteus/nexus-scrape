"""Professional PDF dossier generation for entity investigations."""

from __future__ import annotations

import io
import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable

from nexus_scrape.core.config import get_settings
from nexus_scrape.db import get_graph
from nexus_scrape.models import Entity, Relationship, RiskFactor, RiskScore, RiskSignal

logger = logging.getLogger(__name__)

# ─── Dark-mode colour palette ─────────────────────────────────────────────────

BG_DARK = HexColor("#1a1a2e")
BG_CARD = HexColor("#16213e")
BG_HEADER = HexColor("#0f3460")
TEXT_WHITE = HexColor("#e8e8e8")
TEXT_LIGHT = HexColor("#b0b0b0")
TEXT_ACCENT = HexColor("#00d4ff")

RISK_RED = HexColor("#e74c3c")
RISK_AMBER = HexColor("#f39c12")
RISK_GREEN = HexColor("#27ae60")

GRID_LINE = HexColor("#2c3e50")
GRID_ALT = HexColor("#1e2a3a")


def _risk_color(score: float) -> HexColor:
    if score >= 70:
        return RISK_RED
    if score >= 40:
        return RISK_AMBER
    return RISK_GREEN


def _risk_label(score: float) -> str:
    if score >= 70:
        return "HIGH RISK"
    if score >= 40:
        return "MEDIUM RISK"
    return "LOW RISK"


# ─── Styles ───────────────────────────────────────────────────────────────────

def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()

    def style(name: str, **kw) -> ParagraphStyle:
        return ParagraphStyle(name, **kw)

    return {
        "cover_title": style("cover_title",
            fontName="Helvetica-Bold", fontSize=28, textColor=TEXT_WHITE,
            alignment=TA_CENTER, leading=36, spaceAfter=8),
        "cover_subtitle": style("cover_subtitle",
            fontName="Helvetica", fontSize=14, textColor=TEXT_ACCENT,
            alignment=TA_CENTER, leading=20, spaceAfter=4),
        "cover_meta": style("cover_meta",
            fontName="Helvetica", fontSize=10, textColor=TEXT_LIGHT,
            alignment=TA_CENTER, leading=14),
        "section_header": style("section_header",
            fontName="Helvetica-Bold", fontSize=14, textColor=TEXT_ACCENT,
            leading=18, spaceBefore=12, spaceAfter=6),
        "label": style("label",
            fontName="Helvetica-Bold", fontSize=9, textColor=TEXT_LIGHT,
            leading=12),
        "value": style("value",
            fontName="Helvetica", fontSize=9, textColor=TEXT_WHITE,
            leading=13),
        "value_sm": style("value_sm",
            fontName="Helvetica", fontSize=8, textColor=TEXT_WHITE,
            leading=11),
        "timeline_date": style("timeline_date",
            fontName="Helvetica-Bold", fontSize=9, textColor=TEXT_ACCENT,
            leading=12),
        "timeline_event": style("timeline_event",
            fontName="Helvetica", fontSize=9, textColor=TEXT_WHITE,
            leading=13),
        "neighbor_card": style("neighbor_card",
            fontName="Helvetica", fontSize=8, textColor=TEXT_WHITE,
            leading=11),
        "footer": style("footer",
            fontName="Helvetica", fontSize=7, textColor=TEXT_LIGHT,
            alignment=TA_CENTER),
        "risk_banner": style("risk_banner",
            fontName="Helvetica-Bold", fontSize=22, textColor=TEXT_WHITE,
            alignment=TA_CENTER, leading=28),
        "risk_score_label": style("risk_score_label",
            fontName="Helvetica", fontSize=10, textColor=TEXT_LIGHT,
            alignment=TA_CENTER, leading=14),
        "coi_notice": style("coi_notice",
            fontName="Helvetica-Bold", fontSize=11, textColor=RISK_AMBER,
            alignment=TA_CENTER, leading=16, borderPadding=8),
        "table_header": style("table_header",
            fontName="Helvetica-Bold", fontSize=9, textColor=TEXT_ACCENT,
            leading=12),
        "table_cell": style("table_cell",
            fontName="Helvetica", fontSize=8, textColor=TEXT_WHITE,
            leading=11),
    }


# ─── Page templates ───────────────────────────────────────────────────────────

DARK_BANNER = HexColor("#0d1b2a")
MID_BG = HexColor("#1b2838")


def _make_page_templates(styles: dict[str, ParagraphStyle]) -> list[PageTemplate]:
    """Create cover + body page templates with dark backgrounds and footers."""

    def _cover_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(TEXT_LIGHT)
        canvas.drawCentredString(
            letter[0] / 2, 0.4 * inch,
            f"Nexus Scrape Dossier  |  Confidential  |  Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
        )
        canvas.restoreState()

    def _body_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(TEXT_LIGHT)
        canvas.drawString(0.75 * inch, 0.4 * inch, "CONFIDENTIAL — Nexus Scrape OSINT Platform")
        canvas.drawRightString(
            letter[0] - 0.75 * inch, 0.4 * inch,
            f"Page {doc.page}"
        )
        canvas.restoreState()

    cover_frame = Frame(0, 0, letter[0], letter[1], id="cover")
    body_frame = Frame(
        0.75 * inch, 0.75 * inch,
        letter[0] - 1.5 * inch, letter[1] - 1.5 * inch,
        id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )

    cover_tpl = PageTemplate(
        id="cover",
        frames=[cover_frame],
        onPage=_cover_footer,
    )
    body_tpl = PageTemplate(
        id="body",
        frames=[body_frame],
        onPage=_body_footer,
    )
    return [cover_tpl, body_tpl]


# ─── Data fetching helpers ────────────────────────────────────────────────────

async def _fetch_entity(entity_id: UUID) -> Entity | None:
    pool = get_graph()
    if hasattr(pool, "get_entity_by_id"):
        data = await pool.get_entity_by_id(entity_id)
        if not data:
            return None
        return Entity(**data) if isinstance(data, dict) else data
    row = await pool.single("MATCH (e:Entity {id: $id}) RETURN e", {"id": str(entity_id)})
    if not row:
        return None
    return Entity(**row["e"])


async def _fetch_risk_score(entity_id: UUID) -> RiskScore | None:
    pool = get_graph()
    if hasattr(pool, "get_entity_risk_score"):
        return await pool.get_entity_risk_score(entity_id)
    return None


async def _fetch_timeline(entity_id: UUID) -> list[dict[str, Any]]:
    pool = get_graph()
    if hasattr(pool, "get_entity_timeline"):
        return await pool.get_entity_timeline(entity_id)
    rows = await pool.read_query(
        """
        MATCH (e:Entity {id: $entity_id})-[r]-(other)
        RETURN other.name AS entity_name,
               type(r) AS relationship,
               r.start_date AS start_date,
               r.end_date AS end_date,
               r.strength AS strength,
               r.evidence AS evidence,
               r.source AS source
        ORDER BY r.start_date
        """,
        {"entity_id": str(entity_id)},
    )
    return rows


async def _fetch_neighbors(entity_id: UUID) -> list[dict[str, Any]]:
    pool = get_graph()
    if hasattr(pool, "get_neighbors"):
        return await pool.get_neighbors(entity_id, max_depth=1, min_risk=0.0)
    rows = await pool.read_query(
        """
        MATCH (e:Entity {id: $entity_id})-[r]-(neighbor)
        RETURN neighbor.name AS name,
               neighbor.type AS type,
               neighbor.risk_score AS risk_score,
               neighbor.source AS source,
               type(r) AS relationship,
               r.strength AS strength
        LIMIT 50
        """,
        {"entity_id": str(entity_id)},
    )
    return rows


# ─── PDF builder ──────────────────────────────────────────────────────────────

def _draw_cover_page(story: list, entity: Entity, risk_score: RiskScore, styles: dict) -> None:
    """Build the dark-mode cover page."""
    score = risk_score.overall_score if risk_score else entity.risk_score
    color = _risk_color(score)
    label = _risk_label(score)

    # Spacer to push content down
    story.append(Spacer(1, 1.8 * inch))

    # Entity name
    story.append(Paragraph(entity.name.upper(), styles["cover_title"]))
    story.append(Spacer(1, 0.15 * inch))

    # Entity type badge
    story.append(Paragraph(
        f"<font color='#{TEXT_ACCENT.hexval()[2:]}'>[ {entity.type.value} ]</font>",
        styles["cover_subtitle"],
    ))
    story.append(Spacer(1, 0.5 * inch))

    # Risk score banner
    banner_data = [[
        Paragraph(label, styles["risk_banner"]),
        Paragraph(f"{score:.0f}", styles["risk_banner"]),
    ]]
    banner_table = Table(
        banner_data,
        colWidths=[2.5 * inch, 2 * inch],
        rowHeights=[1.2 * inch],
    )
    banner_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LEFTPADDING", (0, 0), (0, 0), 16),
        ("RIGHTPADDING", (1, 0), (1, 0), 16),
        ("ROUNDEDCORNERS", [8]),
    ]))
    story.append(banner_table)
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(f"Risk Score: {score:.1f} / 100", styles["risk_score_label"]))
    story.append(Spacer(1, 0.6 * inch))

    # Metadata block
    meta_rows = []
    if entity.source:
        meta_rows.append(["Source", entity.source])
    if entity.source_id:
        meta_rows.append(["Source ID", entity.source_id])
    if entity.inception_date:
        meta_rows.append(["Inception", entity.inception_date])
    if entity.properties.get("jurisdiction"):
        meta_rows.append(["Jurisdiction", entity.properties["jurisdiction"]])
    if entity.sanctions_flag:
        meta_rows.append(["Sanctions", "FLAGGED"])
    if entity.pep_flag:
        meta_rows.append(["PEP", "FLAGGED"])

    for label_text, val_text in meta_rows:
        row = [
            Paragraph(label_text, styles["label"]),
            Paragraph(val_text, styles["value"]),
        ]
        meta_rows_t = Table([row], colWidths=[1.5 * inch, 4 * inch])
        meta_rows_t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), GRID_ALT),
            ("BACKGROUND", (1, 0), (1, 0), BG_CARD),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, GRID_LINE),
        ]))
        story.append(meta_rows_t)

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  |  ID: {entity.id}",
        styles["cover_meta"],
    ))
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())


def _draw_entity_profile(story: list, entity: Entity, styles: dict) -> None:
    """Entity profile section with all properties."""
    story.append(Paragraph("Entity Profile", styles["section_header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEXT_ACCENT, spaceAfter=8))

    props = dict(entity.properties)
    props["type"] = entity.type.value
    props["name"] = entity.name
    _score = entity.risk_score.overall_score if hasattr(entity.risk_score, "overall_score") else entity.risk_score
    props["risk_score"] = f"{_score}/100"
    props["confidence"] = f"{entity.confidence:.0%}"
    props["sanctions_flag"] = "YES" if entity.sanctions_flag else "NO"
    props["pep_flag"] = "YES" if entity.pep_flag else "NO"
    if entity.aliases:
        props["aliases"] = ", ".join(entity.aliases)

    rows = []
    for k, v in props.items():
        if v is None or v == "":
            continue
        rows.append([
            Paragraph(str(k).replace("_", " ").title(), styles["label"]),
            Paragraph(str(v), styles["value"]),
        ])

    if rows:
        prop_table = Table(rows, colWidths=[2 * inch, 4.5 * inch])
        prop_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), GRID_ALT),
            ("BACKGROUND", (1, 0), (1, -1), BG_CARD),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, GRID_LINE),
        ]))
        story.append(prop_table)

    story.append(Spacer(1, 0.3 * inch))


def _draw_risk_section(story: list, risk_score: RiskScore, styles: dict) -> None:
    """Risk breakdown table."""
    story.append(Paragraph("Risk Breakdown", styles["section_header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEXT_ACCENT, spaceAfter=8))

    # Overall score bar
    color = _risk_color(risk_score.overall_score)
    bar_data = [[Paragraph(f"Overall: {risk_score.overall_score:.1f} / 100", styles["value"])]]
    bar_table = Table(bar_data, colWidths=[risk_score.overall_score / 100 * 6 * inch, 0.5 * inch],
                      rowHeights=[0.35 * inch])
    bar_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), color),
        ("BACKGROUND", (1, 0), (1, 0), GRID_ALT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 6),
    ]))
    story.append(bar_table)
    story.append(Spacer(1, 0.2 * inch))

    # Factor table
    header = [
        Paragraph("Signal", styles["table_header"]),
        Paragraph("Weight", styles["table_header"]),
        Paragraph("Description", styles["table_header"]),
        Paragraph("Source", styles["table_header"]),
    ]
    table_data = [header]
    for f in risk_score.factors:
        row = [
            Paragraph(f.signal.value.replace("_", " "), styles["table_cell"]),
            Paragraph(f"{f.weight:.0f}", styles["table_cell"]),
            Paragraph(f.description or "-", styles["table_cell"]),
            Paragraph(f.source or "-", styles["table_cell"]),
        ]
        table_data.append(row)

    factor_table = Table(table_data, colWidths=[1.5 * inch, 0.6 * inch, 3 * inch, 1.4 * inch])
    factor_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BG_HEADER),
        ("BACKGROUND", (0, 1), (-1, -1), BG_CARD),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [BG_CARD, GRID_ALT]),
        ("GRID", (0, 0), (-1, -1), 0.3, GRID_LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(factor_table)
    story.append(Spacer(1, 0.3 * inch))


def _draw_coi_notice(story: list, risk_score: RiskScore, styles: dict) -> None:
    """Conflict of interest notice box."""
    if not risk_score.conflict_of_interest:
        return
    coi_data = [[
        Paragraph("⚠  CONFLICT OF INTEREST DETECTED", styles["coi_notice"]),
    ]]
    coi_table = Table(coi_data, colWidths=[6.5 * inch], rowHeights=[0.5 * inch])
    coi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HexColor("#3d2e00")),
        ("BOX", (0, 0), (-1, -1), 1.5, RISK_AMBER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(coi_table)
    if risk_score.conflict_details:
        story.append(Paragraph(risk_score.conflict_details, styles["value_sm"]))
    story.append(Spacer(1, 0.3 * inch))


def _draw_timeline(story: list, timeline: list[dict[str, Any]], styles: dict) -> None:
    """Temporal relationship timeline."""
    story.append(Paragraph("Relationship Timeline", styles["section_header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEXT_ACCENT, spaceAfter=8))

    if not timeline:
        story.append(Paragraph("No temporal relationships recorded.", styles["value"]))
        return

    for i, entry in enumerate(timeline):
        date_str = entry.get("start_date") or entry.get("end_date") or "Unknown date"
        entity_name = entry.get("entity_name") or entry.get("entity") or "Unknown"
        rel_type = entry.get("relationship", "RELATED")
        source = entry.get("source", "")
        evidence = entry.get("evidence", "")

        bg = BG_CARD if i % 2 == 0 else GRID_ALT

        row_data = [[
            Paragraph(date_str, styles["timeline_date"]),
            Paragraph(
                f"<b>{rel_type}</b> — {entity_name}" +
                (f"<br/><font color='#{TEXT_LIGHT.hexval()[2:]}'>{evidence}</font>" if evidence else ""),
                styles["timeline_event"],
            ),
            Paragraph(source, styles["value_sm"]),
        ]]
        row_table = Table(row_data, colWidths=[1.3 * inch, 4.5 * inch, 0.7 * inch],
                          rowHeights=[None])
        row_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, GRID_LINE),
        ]))
        story.append(row_table)
        story.append(Spacer(1, 0.05 * inch))


def _draw_connections(story: list, neighbors: list[dict[str, Any]], styles: dict) -> None:
    """Connections section — grid of neighbor entity cards."""
    story.append(Paragraph("Connections", styles["section_header"]))
    story.append(HRFlowable(width="100%", thickness=1, color=TEXT_ACCENT, spaceAfter=8))

    if not neighbors:
        story.append(Paragraph("No connections discovered yet.", styles["value"]))
        return

    # Group into rows of 3
    card_width = 2.0 * inch
    card_height = 1.0 * inch
    cards_per_row = 3

    for i in range(0, len(neighbors), cards_per_row):
        row_neighbors = neighbors[i:i + cards_per_row]
        cells = []
        for nb in row_neighbors:
            score = nb.get("risk_score", 0)
            color = _risk_color(score)
            nb_type = nb.get("type", "ENTITY")
            nb_name = nb.get("name", "Unknown")[:30]
            nb_rel = nb.get("relationship", "")
            nb_source = nb.get("source", "")

            card_content = [
                Paragraph(f"<b>{nb_name}</b>", styles["neighbor_card"]),
                Paragraph(f"[{nb_type}]", styles["value_sm"]),
                Paragraph(f"Risk: {score:.0f}", styles["value_sm"]),
                Paragraph(nb_rel, styles["value_sm"]),
            ]
            cell_table = Table([[p] for p in card_content], colWidths=[card_width - 0.1 * inch])
            cell_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), BG_CARD),
                ("BOX", (0, 0), (-1, -1), 0.5, color),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            cells.append(cell_table)

        # Pad with empty cells if needed
        while len(cells) < cards_per_row:
            empty = Table([[Paragraph("", styles["value"])]], colWidths=[card_width])
            empty.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BG_DARK)]))
            cells.append(empty)

        row_table = Table([cells], colWidths=[card_width] * cards_per_row)
        row_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(row_table)
        story.append(Spacer(1, 0.15 * inch))


# ─── Main generator ──────────────────────────────────────────────────────────

async def generate_entity_pdf(entity_id: UUID) -> bytes:
    """
    Generate a professional dark-mode PDF dossier for an entity.
    Returns PDF bytes.
    """
    styles = _build_styles()
    page_templates = _make_page_templates(styles)

    buf = io.BytesIO()

    # Use SimpleDocTemplate for the first pass (we add templates manually)
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    # Attach page templates
    doc.addPageTemplates(page_templates)

    story: list = []

    # ── Fetch data ──────────────────────────────────────────────────────────
    entity = await _fetch_entity(entity_id)
    if not entity:
        raise ValueError(f"Entity {entity_id} not found")

    # Build a mock risk score from entity fields if real one unavailable
    risk_score = await _fetch_risk_score(entity_id)
    if not risk_score:
        factors = []
        if entity.sanctions_flag:
            factors.append(RiskFactor(signal=RiskSignal.OFAC_SANCTIONS, weight=40.0,
                                      description="Sanctions flag set", source="entity"))
        if entity.pep_flag:
            factors.append(RiskFactor(signal=RiskSignal.PEP, weight=25.0,
                                      description="PEP flag set", source="entity"))
        risk_score = RiskScore(
            entity_id=entity.id,
            overall_score=entity.risk_score.overall_score if hasattr(entity.risk_score, "overall_score") else entity.risk_score,
            confidence=entity.confidence,
            factors=factors,
        )

    timeline = await _fetch_timeline(entity_id)
    neighbors = await _fetch_neighbors(entity_id)

    # ── Cover page ──────────────────────────────────────────────────────────
    _draw_cover_page(story, entity, risk_score, styles)

    # ── Entity profile ─────────────────────────────────────────────────────
    story.append(NextPageTemplate("body"))
    _draw_entity_profile(story, entity, styles)

    # ── Risk section ───────────────────────────────────────────────────────
    _draw_risk_section(story, risk_score, styles)

    # ── Conflict of interest ───────────────────────────────────────────────
    _draw_coi_notice(story, risk_score, styles)

    # ── Timeline ───────────────────────────────────────────────────────────
    _draw_timeline(story, timeline, styles)

    # ── Connections ────────────────────────────────────────────────────────
    _draw_connections(story, neighbors, styles)

    doc.build(story)
    return buf.getvalue()