from fastapi import FastAPI
from app.api import routes_offer_match

app = FastAPI(title="KLX Job‑Offer Matcher Service")

app.include_router(routes_offer_match.router, tags=["Job‑Offer Matching"])

@app.get("/")
def root():
    return {"message": "Job‑Offer Matcher running ✅"}