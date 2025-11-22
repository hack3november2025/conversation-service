from typing import Dict, List
from bson import ObjectId
from pymongo.collection import Collection

# -------------------------------------------------------
# Weight configuration
# -------------------------------------------------------
DEFAULT_WEIGHTS = {
    "required": 0.6,
    "preferred": 0.3,
    "soft": 0.1,
}


# -------------------------------------------------------
# Helper functions
# -------------------------------------------------------
def score_overlap(job: List[str], cv: List[str]) -> float:
    """
    Compute ratio of overlapping skill keywords between job and CV lists.
    Performs lowercase + substring comparison for flexibility.
    """
    if not job or not cv:
        return 0.0

    job_lower = [s.lower().strip() for s in job if s]
    cv_lower = [s.lower().strip() for s in cv if s]
    match_count = 0

    for j in job_lower:
        for c in cv_lower:
            if j in c or c in j:  # fuzzy containment
                match_count += 1
                break

    return match_count / len(job_lower)


def compute_score(job_doc: Dict, cv_doc: Dict) -> Dict:
    """Compute weighted score between one job offer and one CV document."""
    skills = cv_doc.get("skills", [])
    required = score_overlap(job_doc.get("required_skills_keywords", []), skills)
    preferred = score_overlap(job_doc.get("preferred_skills_keywords", []), skills)
    soft = score_overlap(job_doc.get("soft_skills_keywords", []), skills)

    total = (
        DEFAULT_WEIGHTS["required"] * required +
        DEFAULT_WEIGHTS["preferred"] * preferred +
        DEFAULT_WEIGHTS["soft"] * soft
    )

    return {
        "cv_id": str(cv_doc.get("_id")),
        "full_name": cv_doc.get("full_name"),
        "score_percent": round(total * 100, 2),
        "breakdown": {
            "required": round(required * 100, 1),
            "preferred": round(preferred * 100, 1),
            "soft": round(soft * 100, 1),
        },
    }


# -------------------------------------------------------
# Core matching functions
# -------------------------------------------------------
async def match_job_with_all_cvs(
    job_id: str,
    job_offers: Collection,
    cvs: Collection
) -> Dict:
    """Compare one job offer with all stored CVs and rank results."""
    try:
        raw_job = await job_offers.find_one({"_id": ObjectId(job_id)})
    except Exception:
        return {"error": "Invalid job ID format"}

    if not raw_job:
        return {"error": f"Job offer with id {job_id} not found"}

    # Flatten nested structure if needed but preserve Mongo _id
    if "job_offer" in raw_job:
        job_doc = raw_job["job_offer"]
        job_doc["_id"] = raw_job["_id"]  # preserve for reference/logging
    else:
        job_doc = raw_job

    print(f"👉 Matching job: {job_doc.get('job_title')} (id={job_id})")

    results = []
    async for cv in cvs.find({}):
        results.append(compute_score(job_doc, cv))

    # Sort by descending score
    results.sort(key=lambda x: x["score_percent"], reverse=True)

    try:
        await job_offers.update_one(
            {"_id": raw_job["_id"]}, {"$set": {"fit_scores": results}}
        )
        print(f"✅ Stored {len(results)} scores for job: {job_doc.get('job_title')}")
    except Exception as e:
        print(f"⚠️ Failed to update fit_scores for job {job_id}: {e}")

    return {
        "job_id": job_id,
        "job_title": job_doc.get("job_title"),
        "total_cvs": len(results),
        "top_matches": results[:20],
    }


async def match_job_with_one_cv(
    job_id: str,
    cv_id: str,
    job_offers: Collection,
    cvs: Collection
) -> Dict:
    """Compare one job offer with one specific CV."""
    from bson.errors import InvalidId

    try:
        raw_job = await job_offers.find_one({"_id": ObjectId(job_id)})
        cv_doc = await cvs.find_one({"_id": ObjectId(cv_id)})
    except (InvalidId, Exception):
        return {"error": "Invalid job_id or cv_id format"}

    if not raw_job:
        return {"error": f"Job offer with id {job_id} not found"}
    if not cv_doc:
        return {"error": f"CV with id {cv_id} not found"}

    # Flatten nested job if needed
    if "job_offer" in raw_job:
        job_doc = raw_job["job_offer"]
        job_doc["_id"] = raw_job["_id"]
    else:
        job_doc = raw_job

    print(f"👉 Matching job '{job_doc.get('job_title')}' with CV '{cv_doc.get('full_name')}'")

    score = compute_score(job_doc, cv_doc)
    result = {
        "job_id": job_id,
        "job_title": job_doc.get("job_title"),
        "cv_id": cv_id,
        "cv_name": cv_doc.get("full_name"),
        "score": score,
    }

    # Optionally append this CV’s score into the existing job’s fit_scores
    try:
        existing = raw_job.get("fit_scores", [])
        existing = [s for s in existing if s.get("cv_id") != cv_id]
        existing.append(score)
        await job_offers.update_one(
            {"_id": raw_job["_id"]}, {"$set": {"fit_scores": existing}}
        )
        print(f"✅ Updated fit_scores for job {job_id} with CV {cv_id}")
    except Exception as e:
        print(f"⚠️ Could not update single CV score: {e}")

    return result