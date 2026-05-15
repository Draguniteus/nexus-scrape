"""PDF dossier endpoint — returns dark-mode PDF binary."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from nexus_scrape.services.pdf_generator import generate_entity_pdf

router = APIRouter(prefix="/report", tags=["report"])


@router.get("/{entity_id}")
async def get_entity_pdf(entity_id: UUID) -> Response:
    """
    Generate and download a professional dark-mode PDF dossier for the given entity.

    Returns application/pdf binary with Content-Disposition attachment.
    """
    try:
        pdf_bytes = await generate_entity_pdf(entity_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=dossier_{entity_id}.pdf",
            "Content-Length": str(len(pdf_bytes)),
        },
    )