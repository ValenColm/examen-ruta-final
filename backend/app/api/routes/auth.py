from fastapi import APIRouter, Response, Request, HTTPException
from app.application import use_cases
from app.api.schemas import LoginRequest, LoginResponse, RefreshRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["Autenticación"])

@router.post("/register", response_model=LoginResponse, summary="Registrarse", description="Crea una cuenta de investigador (acreditación 1 por defecto) y devuelve access token + refresh token")
async def register(body: RegisterRequest, response: Response):
    result = await use_cases.register_uc(body.nombre, body.email, body.password, body.cargo)
    response.set_cookie("refresh_token", result["refreshToken"], httponly=True, secure=False, samesite="strict", path="/auth/refresh", max_age=7*24*3600)
    return {"success": True, "data": result}

@router.post("/login", response_model=LoginResponse, summary="Iniciar sesión", description="Autentica al investigador y devuelve access token + refresh token en cookie")
async def login(body: LoginRequest, response: Response):
    result = await use_cases.login_uc(body.email, body.password)
    response.set_cookie("refresh_token", result["refreshToken"], httponly=True, secure=False, samesite="strict", path="/auth/refresh", max_age=7*24*3600)
    return {"success": True, "data": result}

@router.post("/refresh", response_model=LoginResponse, summary="Refrescar access token", description="Usa el refresh token (cookie o body) para obtener nuevo access token")
async def refresh(request: Request, response: Response, body: RefreshRequest = None):
    token = request.cookies.get("refresh_token") or (body.refreshToken if body else None)
    if not token:
        raise HTTPException(status_code=401, detail="Refresh requerido")
    result = await use_cases.refresh_uc(token)
    response.set_cookie("refresh_token", result["refreshToken"], httponly=True, secure=False, samesite="strict", path="/auth/refresh", max_age=7*24*3600)
    return {"success": True, "data": result}
