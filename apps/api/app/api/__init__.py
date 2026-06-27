from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    """註冊所有 API routers。各 router 在後續批次加入。"""
    # 延遲匯入避免在 router 尚未建立時出錯
    try:
        from . import projects, novels, pipeline, assets

        app.include_router(projects.router)
        app.include_router(novels.router)
        app.include_router(pipeline.router)
        app.include_router(assets.router)
    except ImportError:
        # 尚未建立的 router 在此批次可忽略
        pass
