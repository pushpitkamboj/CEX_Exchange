from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import engine, init_db
from app.database import models  # noqa: F401
from app.routers.auth import router as auth_router
from app.routers.exchange import router as exchange_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield
    await engine.dispose()


app = FastAPI(title="CEX assignment solution", version="0.0.1", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(exchange_router)


@app.get("/health")
def health():
    return {"fit_check": "check"}
