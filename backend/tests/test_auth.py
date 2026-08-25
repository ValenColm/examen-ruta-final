import pytest
from app.domain.auth import hash_password, verify_password, create_access_token, verify_access_token, create_refresh_token, verify_refresh_token

@pytest.mark.asyncio
async def test_password_hashing():
    pw = "securePassword123"
    h = hash_password(pw)
    assert h != pw
    assert verify_password(pw, h)
    assert not verify_password("wrong", h)

@pytest.mark.asyncio
async def test_jwt_token(db_conn, researcher_id):
    token = create_access_token({"sub": str(researcher_id), "acc": 3})
    assert token is not None
    payload = verify_access_token(token)
    assert payload["sub"] == str(researcher_id)
    assert payload["acc"] == 3

@pytest.mark.asyncio
async def test_refresh_token(db_conn, researcher_id):
    token = create_refresh_token({"sub": str(researcher_id)})
    payload = verify_refresh_token(token)
    assert payload["sub"] == str(researcher_id)

@pytest.mark.asyncio
async def test_register_uc(db_conn):
    from app.application.use_cases import register_uc, login_uc
    from app.domain.entities import AppError

    email = "register-test@example.com"
    # Limpieza preventiva
    await db_conn.execute("DELETE FROM bio.refresh_tokens WHERE researcher_id IN (SELECT id FROM bio.researchers WHERE email=$1)", email)
    await db_conn.execute("DELETE FROM bio.researchers WHERE email=$1", email)

    try:
        user = await register_uc("Registro Test", email, "clave-segura-123", "Tester")
        assert user["user"]["nivel_acreditacion"] == 1  # mínimo privilegio
        assert user["accessToken"]

        # Login con la cuenta creada
        logged = await login_uc(email, "clave-segura-123")
        assert logged["user"]["id"] == user["user"]["id"]

        # Duplicado -> 409
        with pytest.raises(AppError) as exc:
            await register_uc("Otro", email, "otra-clave-456")
        assert exc.value.status_code == 409
    finally:
        await db_conn.execute("DELETE FROM bio.refresh_tokens WHERE researcher_id IN (SELECT id FROM bio.researchers WHERE email=$1)", email)
        await db_conn.execute("DELETE FROM bio.researchers WHERE email=$1", email)