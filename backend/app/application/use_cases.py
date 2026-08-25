from app.domain.entities import ValidationError, AppError
from app.infrastructure.repositories import avistamiento_repo
from app.domain import auth as auth_domain
from app.infrastructure.repositories import auth_repo
from datetime import datetime, timedelta

async def registrar_avistamiento_uc(actor_id: int, data: dict):
    if not data.get("obs_ref") or not data.get("clasificacion"): raise ValidationError(["obs_ref y clasificacion requeridos"])
    if data["clasificacion"] not in (1,2,3): raise ValidationError(["clasificacion 1-3"])
    return await avistamiento_repo.registrar_avistamiento(data["obs_ref"], actor_id, data["especie_id"], data["sitio_id"], data["clasificacion"], data["lat"], data["lon"], data.get("notas_campo",""))

async def listar_avistamientos_uc(actor_id: int, especie_id=None, sitio_id=None, clasificacion=None, limite=20, marker=None):
    if limite <1 or limite>100: raise ValidationError(["limite 1-100"])
    return await avistamiento_repo.listar_avistamientos(actor_id, especie_id, sitio_id, clasificacion, limite, marker)

async def login_uc(email: str, password: str):
    investigador = await auth_repo.find_investigador_by_email(email)
    if not investigador or not investigador.get("password_hash"): raise AppError("AUTH_INVALID", "Credenciales inválidas", 401)
    if not auth_domain.verify_password(password, investigador["password_hash"]):
        raise AppError("AUTH_INVALID", "Credenciales inválidas", 401)
    payload = {"userId": investigador["id"], "email": investigador["email"], "acreditacion": investigador["nivel_acreditacion"]}
    access = auth_domain.create_access_token(payload)
    refresh = auth_domain.create_refresh_token(payload)
    await auth_repo.store_refresh(investigador["id"], auth_domain.hash_refresh_token(refresh), datetime.utcnow()+timedelta(days=auth_domain.REFRESH_DAYS))
    return {"accessToken": access, "refreshToken": refresh, "user": investigador}

async def register_uc(nombre: str, email: str, password: str, cargo: str = "Investigador"):
    from app.infrastructure.repositories.auth_repo import create_investigador
    existente = await auth_repo.find_investigador_by_email(email)
    if existente:
        raise AppError("AUTH_EMAIL_EXISTS", "El email ya está registrado", 409)
    # Auto-registro con mínimo privilegio: acreditación 1 (público).
    user = await create_investigador(nombre, email, auth_domain.hash_password(password), cargo, nivel=1)
    if not user:
        raise AppError("AUTH_EMAIL_EXISTS", "El email ya está registrado", 409)
    payload = {"userId": user["id"], "email": user["email"], "acreditacion": user["nivel_acreditacion"]}
    access = auth_domain.create_access_token(payload)
    refresh = auth_domain.create_refresh_token(payload)
    await auth_repo.store_refresh(user["id"], auth_domain.hash_refresh_token(refresh), datetime.utcnow()+timedelta(days=auth_domain.REFRESH_DAYS))
    return {"accessToken": access, "refreshToken": refresh, "user": user}

async def refresh_uc(old_refresh: str):
    payload = auth_domain.verify_refresh_token(old_refresh)
    old_hash = auth_domain.hash_refresh_token(old_refresh)
    stored = await auth_repo.find_refresh(old_hash)
    if not stored: raise AppError("AUTH_REFRESH_NOT_FOUND", "Refresh no encontrado", 401)
    if stored["revoked_at"]: raise AppError("AUTH_REFRESH_REVOKED", "Refresh ya usado", 401)
    new_payload = {"userId": payload["userId"], "email": payload["email"], "acreditacion": payload["acreditacion"]}
    new_access = auth_domain.create_access_token(new_payload)
    new_refresh = auth_domain.create_refresh_token(new_payload)
    new_hash = auth_domain.hash_refresh_token(new_refresh)
    await auth_repo.revoke_refresh(old_hash, new_hash)
    from datetime import datetime, timedelta as td
    await auth_repo.store_refresh(payload["userId"], new_hash, datetime.utcnow()+td(days=auth_domain.REFRESH_DAYS))
    return {"accessToken": new_access, "refreshToken": new_refresh}
