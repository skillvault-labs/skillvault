"""SkillVault AI & Repository Intelligence FastAPI application."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.intelligence_router import router as intelligence_router

app = FastAPI(title="SkillVault AI & Repository Intelligence", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(intelligence_router)

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "skillvault-ai-intelligence"}