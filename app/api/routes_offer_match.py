from fastapi import APIRouter, HTTPException
from app.core.db import get_collection
from app.services.offer_matcher import (
    match_job_with_all_cvs,
    match_job_with_one_cv,
)

router = APIRouter()

# 🆕 NEW: Get all job offers
@router.get("/offers")
async def get_all_job_offers():
    """
    Retrieve all job offers stored in the 'job_offers' collection.
    """
    job_offers = await get_collection("job_offers")
    cursor = job_offers.find({}, {"fit_scores": 0})  # exclude fit_scores for readability
    jobs = []
    async for job in cursor:
        jobs.append({
            "job_id": str(job["_id"]),
            "job_title": job.get("job_title"),
            "department": job.get("department"),
            "location": job.get("location"),
            "created_at": job.get("created_at"),
        })
    return {"total": len(jobs), "job_offers": jobs}


@router.get("/offers/{job_id}/match_all")
async def match_offer_with_all_cvs(job_id: str):
    """Compare one job offer with all CVs in the database."""
    job_offers = await get_collection("job_offers")
    cvs = await get_collection("cvs")

    result = await match_job_with_all_cvs(job_id, job_offers, cvs)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/offers/{job_id}/match_cv/{cv_id}")
async def match_offer_with_single_cv(job_id: str, cv_id: str):
    """Compare one job offer with a single CV."""
    job_offers = await get_collection("job_offers")
    cvs = await get_collection("cvs")

    result = await match_job_with_one_cv(job_id, cv_id, job_offers, cvs)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result