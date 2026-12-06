from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import settings
from app.database.session import Base, SessionLocal, engine, ensure_schema_migrations
from app.seed_initial import ensure_initial_benchmark


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    db = SessionLocal()
    try:
        ensure_initial_benchmark(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="THE LAST OPERATOR — Industrial Fault Reasoning Benchmark API",
    description="Automated Visual Task Factory & Deterministic Ground-Truth Benchmark Engine",
    version="1.0.0",
    lifespan=lifespan,
)

settings.generated_dir.mkdir(parents=True, exist_ok=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.allowed_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/generated", StaticFiles(directory=str(settings.generated_dir)), name="generated")
app.include_router(router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["System"])
def root():
    return {
        "name": "THE LAST OPERATOR",
        "docs": "/docs",
        "health": f"{settings.api_v1_prefix}/health",
    }
