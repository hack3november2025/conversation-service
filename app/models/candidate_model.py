from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class Candidate(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    full_name: Optional[str]
    summary: Optional[str]
    skills: List[str] = []
    source_filename: Optional[str]
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)