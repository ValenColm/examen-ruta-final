from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.domain.auth import verify_access_token

security = HTTPBearer(auto_error=False)

async def get_current_actor(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not credentials: raise HTTPException(status_code=401, detail={"codigo":"AUTH_TOKEN_REQUIRED","mensaje":"Token requerido"})
    try:
        payload = verify_access_token(credentials.credentials)
        return {"userId": payload["userId"], "email": payload["email"], "acreditacion": payload["acreditacion"]}
    except Exception as e:
        raise HTTPException(status_code=401, detail={"codigo":"AUTH_INVALID_TOKEN","mensaje":str(e)})
