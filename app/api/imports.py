"""Excel/CSV careers-page import endpoint."""
from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from ..services import importer

router = APIRouter(prefix="/api/import", tags=["import"])


@router.post("/careers")
async def import_careers(file: UploadFile = File(...)):
    data = await file.read()
    return importer.import_bytes(data, file.filename or "")
