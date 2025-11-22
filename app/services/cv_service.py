import os
import json
from datetime import datetime
from fastapi import HTTPException
from dotenv import load_dotenv
from pdfminer.high_level import extract_text
import docx2txt
from openai import AsyncOpenAI
from app.models.candidate_model import Candidate
from app.core.db import get_collection

# -------------------------------------------------------------
# Environment & OpenAI client setup
# -------------------------------------------------------------
load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise RuntimeError("❌ OPENAI_API_KEY missing in environment")

print(f"🔑 Using OpenAI key prefix: {api_key[:10]}...")
client = AsyncOpenAI(api_key=api_key)


# -------------------------------------------------------------
# Helpers
# -------------------------------------------------------------
def ensure_dict_list(items, key):
    """Normalize item list so every element is a dict."""
    out = []
    for i in items or []:
        if isinstance(i, dict):
            out.append(i)
        elif isinstance(i, str):
            out.append({key: i})
    return out


# -------------------------------------------------------------
# File parsing
# -------------------------------------------------------------
async def extract_text_from_file(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Extract text content from PDF or DOCX."""
    if content_type == "application/pdf":
        tmp = f"temp_{filename}"
        with open(tmp, "wb") as f:
            f.write(file_bytes)
        return extract_text(tmp)

    elif content_type in [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    ]:
        tmp = f"temp_{filename}"
        with open(tmp, "wb") as f:
            f.write(file_bytes)
        return docx2txt.process(tmp)

    raise HTTPException(status_code=400, detail="Only PDF or DOCX files are supported.")


# -------------------------------------------------------------
# LLM-powered CV parsing
# -------------------------------------------------------------
async def analyze_cv_with_ai(cv_text: str) -> dict:
    """Use GPT‑5.1 to extract structured information from CV text."""
    system_prompt = """
    You are an AI CV parser.
    Always return STRICT JSON matching this schema:

    {
      "full_name": "",
      "email": "",
      "phone": "",
      "location": "",
      "current_role": "",
      "summary": "",
      "skills": [""],
      "education": [
        {"degree": "", "institution": "", "start_date": "", "end_date": "", "grade": ""}
      ],
      "experience": [
        {"title": "", "organization": "", "period": "", "responsibilities": [""]}
      ],
      "internships": [],
      "publications": [],
      "achievements": [],
      "fit_metrics": {"total_experience_years": 0}
    }

    Guidelines:
    - Return ONLY valid JSON. No Markdown, no commentary.
    - If any value is unknown, use empty strings or empty arrays.
    """

    user_prompt = f"Extract structured candidate data from this CV text:\n\n{cv_text[:6000]}"

    try:
        response = await client.chat.completions.create(
            model="gpt-5.1",
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw = response.choices[0].message.content.strip()
    except Exception as e:
        print("❌ OpenAI request failed:", e)
        raise HTTPException(status_code=500, detail=f"OpenAI request failed: {e}")

    # Parse output JSON safely
    try:
        data = json.loads(raw)
    except Exception:
        try:
            cleaned = raw[raw.find("{"): raw.rfind("}") + 1]
            data = json.loads(cleaned)
        except Exception as e:
            print("❌ Could not parse AI output as JSON:", e)
            data = {}
    return data


# -------------------------------------------------------------
# Full processing pipeline
# -------------------------------------------------------------
async def process_and_save_cv(file):
    """Extract CV ➜ Analyze with AI ➜ Normalize ➜ Save to Mongo."""
    # Step 1. Extract text
    try:
        file_bytes = await file.read()
        text = await extract_text_from_file(file_bytes, file.filename, file.content_type)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"File extraction failed: {e}")

    # Step 2. GPT‑5.1 analysis
    ai_data = await analyze_cv_with_ai(text)

    # Step 3. Normalize data for schema compatibility
    ai_data["publications"] = ensure_dict_list(ai_data.get("publications"), "title")
    ai_data["education"] = ensure_dict_list(ai_data.get("education"), "degree")
    ai_data["experience"] = ensure_dict_list(ai_data.get("experience"), "title")
    ai_data["internships"] = ensure_dict_list(ai_data.get("internships"), "title")

    # Step 4. Create candidate object
    try:
        candidate = Candidate(
            **ai_data,
            source_filename=file.filename,
        ).dict(by_alias=True)
    except Exception as e:
        print("❌ Data validation failed:", e)
        raise HTTPException(status_code=422, detail=f"Candidate validation failed: {e}")

    # Step 5. Save to MongoDB
    cv_collection = await get_collection("cvs")
    if cv_collection is not None:
        try:
            result = await cv_collection.insert_one(candidate)
            candidate["_id"] = str(result.inserted_id)
            candidate["analyzed_at"] = datetime.utcnow().isoformat()
            print("✅ Stored CV with _id:", candidate["_id"])
        except Exception as e:
            print("❌ Database insert error:", e)
            raise HTTPException(status_code=500, detail=f"DB insert failed: {e}")
    else:
        print("⚠️ Skipping insert: collection not available")

    return candidate