"""Hash de contraseñas, tokens JWT, revocación al cerrar sesión y bloqueo por intentos."""
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from . import config

ALGORITMO = "HS256"
MAX_BYTES_BCRYPT = 72   # bcrypt solo lee los primeros 72 bytes


# ---------------------------------------------------------------- contraseñas
def hashear(password):
    datos = password.encode("utf-8")
    if len(datos) > MAX_BYTES_BCRYPT:
        raise ValueError("La contraseña no puede pasar de 72 bytes")
    return bcrypt.hashpw(datos, bcrypt.gensalt(rounds=12)).decode("ascii")


def verificar(password, hash_guardado):
    datos = password.encode("utf-8")
    if len(datos) > MAX_BYTES_BCRYPT:
        return False
    try:
        return bcrypt.checkpw(datos, hash_guardado.encode("ascii"))
    except ValueError:
        return False


# Se usa cuando el usuario no existe, para que la respuesta tarde lo mismo
# y no se pueda adivinar qué usernames están registrados.
HASH_FALSO = hashear("contraseña-que-nadie-usa-123")


# --------------------------------------------------------------------- tokens
_revocados = {}          # jti -> momento en que expira el token
_candado = threading.Lock()


def crear_token(username, rol):
    ahora = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "rol": rol,
        "jti": uuid.uuid4().hex,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=config.JWT_MINUTOS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=ALGORITMO)


def leer_token(token):
    """Devuelve el contenido del token o None si es inválido, expiró o fue revocado."""
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[ALGORITMO],
                             options={"require": ["exp", "sub", "jti"]})
    except jwt.PyJWTError:
        return None
    with _candado:
        if payload["jti"] in _revocados:
            return None
    return payload


def revocar(token):
    """Invalida un token (cierre de sesión). Si ya expiró no hace falta guardarlo."""
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[ALGORITMO])
    except jwt.PyJWTError:
        return
    with _candado:
        ahora = time.time()
        for jti in [j for j, exp in _revocados.items() if exp < ahora]:
            del _revocados[jti]
        _revocados[payload["jti"]] = payload["exp"]


# ------------------------------------------------------------ intentos fallidos
MAX_FALLOS = 5
BLOQUEO_SEGUNDOS = 15 * 60
_fallos = {}             # clave -> [cantidad, bloqueado_hasta]


def segundos_de_bloqueo(clave):
    with _candado:
        registro = _fallos.get(clave)
        if not registro:
            return 0
        restante = registro[1] - time.time()
        if restante <= 0 and registro[1] > 0:
            del _fallos[clave]
            return 0
        return max(0, int(restante))


def registrar_fallo(clave):
    with _candado:
        registro = _fallos.setdefault(clave, [0, 0.0])
        registro[0] += 1
        if registro[0] >= MAX_FALLOS:
            registro[1] = time.time() + BLOQUEO_SEGUNDOS


def limpiar_fallos(clave):
    with _candado:
        _fallos.pop(clave, None)
