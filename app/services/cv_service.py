import json
from fastapi import HTTPException
from pdfminer.high_level import extract_text
import docx2txt
from openai import AsyncOpenAI
from dotenv import load_dotenv
import os
from datetime import datetime
from app.models.candidate_model import Candidate
from app.core.db import get_collection

load_dotenv()
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ---------- FILE EXTRACTION ----------
async def extract_text_from_file(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Extract text from uploaded PDF or DOCX file."""
    if content_type == "application/pdf":
        temp_path = f"temp_{filename}"
        with open(temp_path, "wb") as f:
            f.write(file_bytes)
        return extract_text(temp_path)

    elif content_type in [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    ]:
        temp_path = f"temp_{filename}"
        with open(temp_path, "wb") as f:
            f.write(file_bytes)
        return docx2txt.process(temp_path)

    else:
        raise HTTPException(status_code=400, detail="Only PDF or DOCX files are supported.")


# ---------- AI PARSING ----------
async def analyze_cv_with_ai(cv_text: str) -> dict:
    """Use GPT‑5.1 to extract structured candidate info into standard JSON."""
    system_prompt = """
    You are an AI CV parser.
    Always return STRICT JSON following this structure:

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

    Return ONLY valid JSON — no commentary, no explanations.
    If a field is unknown, use empty string or empty list.
    """

    user_prompt = f"Extract structured data from the following CV text:\n\n{cv_text[:6000]}"

    response = await client.chat.completions.create(
        model="gpt-5.1",
        temperature=0.2,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    raw = response.choices[0].message.content.strip()
    try:
        return json.loads(raw)
    except Exception:
        try:
            cleaned = raw[raw.find("{") : raw.rfind("}") + 1]
            return json.loads(cleaned)
        except Exception as e:
            print("❌ Could not parse AI output:", e)
            return {}


# ---------- MAIN PIPELINE ----------
async def process_and_save_cv(file):
    """Pipeline: extract → analyze (AI) → insert in Mongo."""
    # 1. Extract
    file_bytes = await file.read()
    text = await extract_text_from_file(file_bytes, file.filename, file.content_type)

    # 2. Analyze with AI
    ai_data = await analyze_cv_with_ai(text)

    # 3. Build candidate structure
    candidate = Candidate(**ai_data, source_filename=file.filename).dict(by_alias=True)

    # 4. Save to Mongo
    cv_collection = await get_collection("cvs")
    if cv_collection:
        try:
            result = await cv_collection.insert_one(candidate)
            print("✅ Stored CV with _id:", result.inserted_id)
            candidate["_id"] = str(result.inserted_id)
            candidate["analyzed_at"] = datetime.utcnow().isoformat()
        except Exception as e:
            print("❌ Insert error:", e)
    else:
        print("⚠️ Skipping insert: no collection available")

    return candidate