from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import router as api_router
from app.api.v1.topic_management.topic_routes import router as topic_router

app = FastAPI(
    title="Topic Management",
    description="APIs for managing topics, instructors, and lesson schedules"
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

# include other APIs
app.include_router(api_router, prefix="/api/v1")

# include topic APIs with /topic prefix
app.include_router(topic_router, prefix="/api/v1/topic")

@app.get("/")
def read_root():
    return {"message": "Welcome to IonCudos API"}
