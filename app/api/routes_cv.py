from fastapi import APIRouter, UploadFile, File
from app.services.cv_service import process_and_save_cv

router = APIRouter()

@router.post("/upload")
async def upload_cv(file: UploadFile = File(...)):
    """Upload a CV (PDF or DOCX) → extract + analyze + save."""
    candidate = await process_and_save_cv(file)
    return {"success": True, "candidate": candidate}