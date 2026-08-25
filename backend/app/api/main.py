from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.domain.entities import AppError
from app.api.routes import auth, avistamientos, copilot
from app.api.middlewares.correlation import CorrelationMiddleware

app = FastAPI(
    title="Bioma API",
    version="1.0.0",
    description="API para plataforma de monitoreo de fauna - Fundación Yarumo",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)
app.add_middleware(CorrelationMiddleware)

app.include_router(auth.router, tags=["Autenticación"])
app.include_router(avistamientos.router, tags=["Avistamientos"])
app.include_router(copilot.router, tags=["Copilot RAG"])

@app.get("/health", tags=["Health"], summary="Health check")
async def health():
    return {"status": "ok"}

@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": {"codigo": exc.codigo, "mensaje": exc.mensaje}, "correlationId": getattr(request.state, "correlation_id", None)})
