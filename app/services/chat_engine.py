import os
import json
import faiss
import numpy as np
from bson import ObjectId
from sentence_transformers import SentenceTransformer
from openai import AsyncOpenAI
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

# ---- Environment setup ----
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
client = AsyncOpenAI(api_key=OPENAI_API_KEY)

# ---- Embedding model and FAISS configuration ----
MODEL = SentenceTransformer("all-MiniLM-L6-v2")
EMBED_DIM = 384
INDEX = None
CV_IDS = []


# ----------------------------------------------------
# 1. Build FAISS index from all CVs
# ----------------------------------------------------
async def build_index(cvs_cursor):
    """Load all CVs from Mongo and build a FAISS index."""
    global INDEX, CV_IDS
    CV_IDS.clear()

    cvs = await cvs_cursor.to_list(length=None)
    if not cvs:
        return 0

    texts = []
    for cv in cvs:
        combined = (
            " ".join(cv.get("skills", []))
            + " "
            + cv.get("summary", "")
            + " "
            + " ".join(s.get("degree", "") for s in cv.get("education", []))
        )
        texts.append(combined)
        CV_IDS.append(str(cv["_id"]))  # Convert ObjectId to string

    vectors = MODEL.encode(texts, normalize_embeddings=True)
    INDEX = faiss.IndexFlatIP(EMBED_DIM)
    INDEX.add(np.array(vectors, dtype=np.float32))
    print(f"✅ FAISS index built with {len(CV_IDS)} CVs.")
    return len(CV_IDS)


# ----------------------------------------------------
# 2. Semantic search inside FAISS
# ----------------------------------------------------
async def semantic_search(query: str, top_k: int = 5):
    """Return top_k most semantically similar CVs for query."""
    if INDEX is None:
        return {"error": "Index not built yet. Please POST /vectorize first."}

    q_vec = MODEL.encode([query], normalize_embeddings=True)
    D, I = INDEX.search(np.array(q_vec, dtype=np.float32), top_k)
    return [
        {"cv_id": CV_IDS[idx], "similarity": float(score)}
        for score, idx in zip(D[0], I[0])
    ]


# ----------------------------------------------------
# Utility: Convert BSON / ObjectId to JSON-safe
# ----------------------------------------------------
def make_json_safe(data):
    """Recursively convert ObjectIds and datetimes to JSON-safe strings."""
    if isinstance(data, list):
        return [make_json_safe(i) for i in data]
    elif isinstance(data, dict):
        return {k: make_json_safe(v) for k, v in data.items()}
    elif isinstance(data, ObjectId):
        return str(data)
    elif isinstance(data, datetime):
        return data.isoformat()
    else:
        return data


# ----------------------------------------------------
# 3. GPT reasoning (optional summarization or comparison)
# ----------------------------------------------------
async def gpt_reason(query: str, cvs_docs: list):
    """
    Combine recruiter query and selected CV data into a GPT response.
    """
    # Convert any unsafely-typed data first
    safe_docs = [make_json_safe(cv) for cv in cvs_docs]

    # Now it's safe to serialize
    context = "\n\n".join(json.dumps(cv, ensure_ascii=False) for cv in safe_docs)

    prompt = (
        f"You are an AI recruiter assistant.\n"
        f"Recruiter query: {query}\n"
        f"Candidate Data:\n{context}\n\n"
        f"Answer clearly for recruiter."
    )

    try:
        response = await client.chat.completions.create(
            model="gpt-5.1",
            temperature=0.2,
            messages=[
                {"role": "system", "content": "You are an expert in recruiting searches."},
                {"role": "user", "content": prompt},
            ],
        )
        return response.choices[0].message.content
    except Exception as e:
        print("❌ GPT reasoning error:", e)
        return "Error generating reasoning."