from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.pipeline import check_claim
from app.schemas import FactCheckRequest, FactCheckResponse

app = FastAPI(title="MOE-FactCheck API", version="0.1.0")

# CORS configuration - must be added first
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins in development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/check", response_model=FactCheckResponse)
async def check(request: FactCheckRequest) -> FactCheckResponse:
    return await check_claim(request.claim)
