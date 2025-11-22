from fastapi import FastAPI
from app.api import routes_chat

app = FastAPI(title="KLX Conversational CV Search Service")

app.include_router(routes_chat.router, tags=["Conversational Search"])

@app.get("/")
def root():
    return {"message": "Conversational CV Search running ✅"}