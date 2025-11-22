from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class Education(BaseModel):
    degree: Optional[str]
    institution: Optional[str]
    start_date: Optional[str]
    end_date: Optional[str]
    grade: Optional[str] = None


class Experience(BaseModel):
    title: Optional[str]
    organization: Optional[str]
    period: Optional[str]
    responsibilities: Optional[List[str]] = []


class Candidate(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    full_name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    current_role: Optional[str]
    summary: Optional[str]
    skills: List[str] = []
    education: List[Education] = []
    experience: List[Experience] = []
    internships: List[Experience] = []
    publications: List[Dict[str, Any]] = []
    achievements: List[str] = []
    fit_metrics: Dict[str, Any] = {}
    source_filename: Optional[str]
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    analyzed_at: Optional[datetime] = None