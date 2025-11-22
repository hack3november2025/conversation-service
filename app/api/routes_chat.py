from fastapi import APIRouter, HTTPException, Query
from app.core.db import get_collection
from app.services.chat_engine import build_index, semantic_search, gpt_reason
from bson import ObjectId

router = APIRouter()

@router.post("/vectorize")
async def vectorize_all_cvs():
    """Embed & index all CVs into FAISS."""
    cvs_coll = await get_collection("cvs")
    count = await build_index(cvs_coll.find({}))
    return {"message": "index_built", "cv_count": count}

@router.get("/chat")
async def chat_query(q: str = Query(..., description="Recruiter NL query"), top_k: int = 5):
    """Run a natural‑language query over CVs + GPT reasoning."""
    cvs_coll = await get_collection("cvs")
    results = await semantic_search(q, top_k)
    if "error" in results:
        raise HTTPException(status_code=400, detail=results["error"])

    cv_ids = [ObjectId(r["cv_id"]) for r in results]
    cvs_docs = await cvs_coll.find({"_id": {"$in": cv_ids}}).to_list(length=None)
    answer = await gpt_reason(q, cvs_docs)
    return {"query": q, "top_results": results, "answer": answer}