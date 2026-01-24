from fastapi import APIRouter
from app.api.v1.auth.routes import auth_router
from app.api.v1.quran.routes import quran_router
from app.api.v1.auth.oauth_routes import oauth_router

# This is the variable main.py is trying to import
api_router = APIRouter()

api_router.include_router(
    prefix="/auth",
    tags=["auth"],
    router=auth_router
)

api_router.include_router(
    prefix="/quran",
    tags=["quran"],
    router=quran_router
)

api_router.include_router(
    prefix="/oauth", 
    tags=["oauth"], 
    router=oauth_router
)

@api_router.get("/status")
def status():
    return {"status": "API v1 is working"}