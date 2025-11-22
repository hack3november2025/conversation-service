from fastapi import FastAPI
from app.api import routes_cv

app = FastAPI(title="KLX CV Ingestion Microservice")

app.include_router(routes_cv.router, prefix="/cv", tags=["CV Upload"])

@app.get("/")
def root():
    return {"message": "KLX CV microservice running ✅"}