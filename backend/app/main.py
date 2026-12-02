from fastapi import FastAPI

from app.api.routes import claims, policies
from app import models  # noqa: F401 - registers ORM models for migration metadata


app = FastAPI(
    title="ClaimGuard AI API",
    description="Claim intake and review API. Claims remain pending human review.",
    version="0.1.0",
)
app.include_router(policies.router, prefix="/api/v1")
app.include_router(claims.router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
