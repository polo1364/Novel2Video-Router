from fastapi import FastAPI

from . import assets, novels, pipeline, projects


def register_routers(app: FastAPI) -> None:
    """註冊所有 API routers。"""
    app.include_router(projects.router)
    app.include_router(novels.router)
    app.include_router(pipeline.router)
    app.include_router(assets.router)
