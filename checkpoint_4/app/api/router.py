from fastapi import APIRouter

from app.api.routes import auth, history, predictions, stats, system

router = APIRouter()
for module in (system, auth, predictions, history, stats):
    router.include_router(module.router)
