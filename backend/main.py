"""Health-only until Member 4's authenticated canonical application is integrated."""
from fastapi import FastAPI

app = FastAPI(title="SkillVault AI service", version="1.0.0")

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "skillvault-ai-intelligence", "analysis_api": "disabled_pending_auth_integration"}
