"""Dependencias de FastAPI para proteger rutas y endpoints."""
from fastapi import Depends, HTTPException, Request

from . import config, db, security


def sacar_token(request):
    """Acepta el token en el encabezado Authorization (Postman) o en la cookie (navegador)."""
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get(config.COOKIE_NAME)


def usuario_desde_token(token):
    """Valida el token y devuelve {username, rol}. Lanza 401 si algo no cuadra."""
    if not token:
        raise HTTPException(status_code=401, detail="No has iniciado sesión",
                            headers={"WWW-Authenticate": "Bearer"})
    payload = security.leer_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="La sesión no es válida o ya expiró",
                            headers={"WWW-Authenticate": "Bearer"})
    # Se vuelve a consultar la base para que un usuario desactivado pierda el acceso
    # de inmediato y para tomar el rol actual, no el que venía en el token.
    usuario = db.buscar_usuario(payload["sub"])
    if not usuario or not usuario["activo"]:
        raise HTTPException(status_code=401, detail="Usuario no autorizado",
                            headers={"WWW-Authenticate": "Bearer"})
    return {"username": usuario["username"], "rol": usuario["rol"]}


def usuario_actual(request: Request):
    return usuario_desde_token(sacar_token(request))


def requiere_rol(*roles):
    def revisar(usuario=Depends(usuario_actual)):
        if usuario["rol"] not in roles:
            raise HTTPException(status_code=403, detail="No tienes permisos para esta acción")
        return usuario
    return revisar
