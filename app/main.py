from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.ai_matching import router as ai_matching_router
from app.api.health import router as health_router
from app.api.jobs import router as jobs_router
from app.api.location_search import router as location_search_router
from app.api.observability import router as observability_router
from app.api.reference_grid import router as reference_grid_router
from app.api.reference_sources import router as reference_sources_router
from app.api.runtime import router as runtime_router
from app.api.tile_cache import router as tile_cache_router
from app.api.uploads import router as uploads_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    settings.ensure_directories()

    app = FastAPI(
        title="Georref SaaS",
        version="0.1.0",
        description="API para georreferenciamento automático de imagens.",
    )
    app.include_router(health_router)
    app.include_router(ai_matching_router)
    app.include_router(jobs_router)
    app.include_router(location_search_router)
    app.include_router(reference_sources_router)
    app.include_router(reference_grid_router)
    app.include_router(tile_cache_router)
    app.include_router(uploads_router)
    app.include_router(observability_router)
    app.include_router(runtime_router)

    static_dir = Path(__file__).parent / "web" / "static"
    docs_dir = Path(__file__).parent.parent / "docs"
    app.mount("/ui", StaticFiles(directory=static_dir, html=True), name="ui")

    @app.get("/", include_in_schema=False)
    def redirect_to_ui() -> RedirectResponse:
        return RedirectResponse(url="/ui/")

    @app.get("/docs-portal", include_in_schema=False)
    def redirect_to_docs() -> RedirectResponse:
        return RedirectResponse(url="/ui/docs.html")

    @app.get("/api/v1/docs/content", include_in_schema=False, response_class=PlainTextResponse)
    def serve_doc_content(path: str) -> str:
        """Serve conteúdo Markdown dos arquivos de documentação em docs/."""
        # Sanitize: apenas arquivos .md dentro da pasta docs/
        safe_name = Path(path.replace("docs/", "").replace("\\", "/")).name
        if not safe_name.endswith(".md"):
            raise HTTPException(status_code=400, detail="Apenas arquivos .md são permitidos.")
        doc_path = docs_dir / safe_name
        try:
            doc_path.resolve().relative_to(docs_dir.resolve())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Caminho inválido.") from exc
        if not doc_path.is_file():
            raise HTTPException(status_code=404, detail=f"Documento não encontrado: {safe_name}")
        return doc_path.read_text(encoding="utf-8")

    return app


app = create_app()
