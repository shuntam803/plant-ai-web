from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .logging_setup import configure_logging
from .routes import router

# アプリ起動前にディレクトリ作成とログ設定を実施
config.ensure_directories()
configure_logging(config.LOG_LEVEL, config.LOG_FILE)

app = FastAPI(title="Plant AI Web MVP")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(config.APP_ROOT / "static")), name="static")
app.include_router(router)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(config.INDEX_FILE)


@app.get("/mock")
async def index_mock() -> FileResponse:
    return FileResponse(config.INDEX_FILE)


@app.get("/google")
async def index_google() -> FileResponse:
    return FileResponse(config.INDEX_FILE)


@app.get("/plantid")
async def index_plantid() -> FileResponse:
    return FileResponse(config.INDEX_FILE)


@app.get("/plantnet")
async def index_plantnet() -> FileResponse:
    return FileResponse(config.INDEX_FILE)


@app.get("/combined")
async def index_combined() -> FileResponse:
    return FileResponse(config.INDEX_FILE)


@app.get("/favicon.ico")
async def favicon() -> FileResponse:
    if not config.FAVICON_FILE.exists():
        raise HTTPException(status_code=404, detail="favicon not found")
    return FileResponse(config.FAVICON_FILE)
