# core.py
import time
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import AppConfigs, DbConfigs
from app.utils.logger_setup import logger
from app.api.v1.endpoints.instagram_scraper_api import router  # Import the endpoints
from app.repositories.db.db_utils import initialize_database

app_config = AppConfigs()
dbConfigs = DbConfigs()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Lifespan event handler for database initialization."""
    # Startup
    try:
        initialize_database()
        logger.info("Application startup completed successfully")
    except Exception as e:
        logger.critical(f"Application startup failed: {e}")
        raise e
    yield
    # Shutdown (if needed)
    logger.info("Application shutdown")


app = FastAPI(
    title=app_config.title,
    version=app_config.version,
    swagger_ui_parameters={"docExpansion": "none", "syntaxHighlight.theme": "obsidian"},
    root_path="/instagram_scrapper",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Middleware to measure request time
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# Health check route
@app.get("/")
async def index():
    return "Hello"


# Register all endpoints
app.include_router(router)
