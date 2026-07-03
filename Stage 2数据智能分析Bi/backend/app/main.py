"""FastAPI 主入口 —— 挂载所有路由 + CORS。"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .routers import dashboard, explain, query

app = FastAPI(title="供应链物流智能分析平台 · Stage 2", version="1.0.0")

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.server.cors_origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router, prefix="/api")
app.include_router(query.router, prefix="/api")
app.include_router(explain.router, prefix="/api")


@app.get("/")
def root():
    return {"service": "supply-chain-bi", "stage": 2, "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.server.host, port=settings.server.port, reload=True)
