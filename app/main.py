from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.config import settings
from app.api.v1.router import api_router

# Import the async function directly
from app.db.init_db import create_database_if_not_exists

# Assuming you have this file. If not, comment out the import and the await call.
# from app.db.alembic_check import check_alembic_version

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for handling startup and shutdown events.
    """
    # --- Startup Logic ---
    print("Starting up application...")
    
    # 1. Ensure database exists
    await create_database_if_not_exists()

    # 2. Ensure Alembic is managing schema (Optional: Uncomment if you have this file)
    # await check_alembic_version()
    
    print("Startup complete.")
    
    yield
    
    # --- Shutdown Logic ---
    print("Shutting down application...")

# Create the app instance
app = FastAPI(
    title=getattr(settings, "PROJECT_NAME", "Standard Quran Web App"),
    version="1.0.0",
    lifespan=lifespan 
)

# Include Routers
app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def root():
    return {"message": "Welcome to the App"}