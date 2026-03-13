from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .db.models import Base
from .core.database import engine

from app.api.v1.routes import router as api_router
from app.api.v1.topic_management.topic_routes import router as topic_router

app = FastAPI(
    title="Swagger UI",
    description="API documentation for IonCudos",
)

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:8000",
    "http://localhost:3002",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the main API router
app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {"message": "Welcome to IonCudos API", "status": "Online"}

@app.get("/")
def read_root():
    return {"message": "Welcome to IonCudos API"}