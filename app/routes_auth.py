"""Rutas de autenticación: login, logout y consulta de la sesión."""
import math

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import config, db, security
from .deps import sacar_token, usuario_actual

router = APIRouter(prefix="/auth", tags=["Autenticación"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


def _normalizar_identificador(valor: str) -> str:
    limpio = valor.strip()
    if "@" in limpio:
        local, dominio = limpio.split("@", 1)
        if dominio.lower() == "utmetropolitana.edu.mx" and local:
            return local
    return limpio


@router.post("/login")
def login(datos: LoginIn, request: Request, response: Response):
    entrada = datos.username.strip()
    username = _normalizar_identificador(entrada)
    ip = request.client.host if request.client else "desconocida"
    clave = f"{ip}|{username.lower()}"

    espera = security.segundos_de_bloqueo(clave)
    if espera:
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos fallidos. Intenta de nuevo en {math.ceil(espera / 60)} minuto(s).",
            headers={"Retry-After": str(espera)},
        )

    usuario = db.buscar_usuario(entrada) or (
        db.buscar_usuario(username) if username != entrada else None
    )
    hash_guardado = usuario["password_hash"] if usuario else security.HASH_FALSO
    coincide = security.verificar(datos.password, hash_guardado)

    if not (usuario and usuario["activo"] and coincide):
        security.registrar_fallo(clave)
        # mismo mensaje para usuario inexistente, inactivo o contraseña incorrecta
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    security.limpiar_fallos(clave)
    token = security.crear_token(usuario["username"], usuario["rol"])
    response.set_cookie(
        key=config.COOKIE_NAME, value=token, max_age=config.JWT_MINUTOS * 60,
        httponly=True, samesite="lax", secure=config.COOKIE_SECURE, path="/",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expira_en_segundos": config.JWT_MINUTOS * 60,
        "usuario": {"username": usuario["username"], "rol": usuario["rol"]},
    }


@router.post("/logout")
def logout(request: Request, response: Response):
    token = sacar_token(request)
    if token:
        security.revocar(token)
    response.delete_cookie(key=config.COOKIE_NAME, path="/")
    return {"mensaje": "Sesión cerrada"}


@router.get("/me")
def me(usuario=Depends(usuario_actual)):
    return usuario
