from pdfminer.high_level import extract_text
import docx2txt
from fastapi import HTTPException
from app.core.db import cv_collection
from app.models.candidate_model import Candidate
from openai import AsyncOpenAI
from dotenv import load_dotenv
import os
import json
from datetime import datetime

load_dotenv()
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ---------- Helper Functions ----------

async def extract_text_from_file(file_bytes: bytes, filename: str, content_type: str) -> str:
    """Extract plain text from CV file."""
    if content_type == "application/pdf":
        tmp_path = f"temp_{filename}"
        with open(tmp_path, "wb") as f:
            f.write(file_bytes)
        return extract_text(tmp_path)

    elif content_type in [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    ]:
        tmp_path = f"temp_{filename}"
        with open(tmp_path, "wb") as f:
            f.write(file_bytes)
        return docx2txt.process(tmp_path)

    else:
        raise HTTPException(status_code=400, detail="Only PDF or DOCX files are supported.")


async def analyze_cv_with_ai(cv_text: str) -> dict:
    """Use GPT‑5.1 to parse a CV into structured JSON fields."""
    prompt = f"""
    You are an HR assistant AI that extracts structured data from candidate CVs.

    Extract and return a valid JSON object with these fields:
    - full_name (string)
    - email (string or null)
    - phone (string or null)
    - location (string or null)
    - current_role (string or null)
    - education (list of degrees/institutions)
    - skills (list of distinct technologies or competencies)
    - total_experience_years (float, approximate total professional years)
    - summary (short text summary, 2–3 sentences)

    CV CONTENT:
    {cv_text[:6000]}
    """

    response = await client.chat.completions.create(
        model="gpt-5.1",
        messages=[
            {"role": "system", "content": "You are an intelligent CV parser that returns JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
    )

    # Try parsing the output
    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {"summary": raw}

    return data


# ---------- Main processing flow ----------

async def process_and_save_cv(file):
    """Extract CV text, analyze with AI, and save to MongoDB."""
    file_bytes = await file.read()
    text = await extract_text_from_file(file_bytes, file.filename, file.content_type)

    # Get AI‑structured data
    ai_data = await analyze_cv_with_ai(text)

    # Merge into our model structure
    candidate = Candidate(
        full_name=ai_data.get("full_name", "Unknown"),
        summary=ai_data.get("summary", text[:400]),
        skills=ai_data.get("skills", []),
        source_filename=file.filename,
    ).dict()

    candidate["email"] = ai_data.get("email")
    candidate["phone"] = ai_data.get("phone")
    candidate["location"] = ai_data.get("location")
    candidate["current_role"] = ai_data.get("current_role")
    candidate["fit_metrics"] = {"total_experience_years": ai_data.get("total_experience_years", 0)}
    candidate["education"] = ai_data.get("education", [])

    # Save to DB
    result = await cv_collection.insert_one(candidate)
    candidate["_id"] = str(result.inserted_id)
    candidate["analyzed_at"] = datetime.utcnow().isoformat()
    return candidate