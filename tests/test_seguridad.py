import jwt
import pytest

from app import config, security


def test_hash_y_verificacion():
    h = security.hashear("ClaveSegura123")
    assert h != "ClaveSegura123"
    assert security.verificar("ClaveSegura123", h)
    assert not security.verificar("otra-clave-123", h)


def test_contrasena_demasiado_larga():
    with pytest.raises(ValueError):
        security.hashear("a" * 73)
    assert not security.verificar("a" * 73, security.HASH_FALSO)


def test_token_valido():
    token = security.crear_token("admin", "admin")
    payload = security.leer_token(token)
    assert payload["sub"] == "admin" and payload["rol"] == "admin"


def test_token_alterado_o_con_otra_firma():
    falso = jwt.encode({"sub": "admin", "jti": "1", "exp": 9999999999}, "otra-firma-" * 4, algorithm="HS256")
    assert security.leer_token(falso) is None
    assert security.leer_token("esto-no-es-un-token") is None


def test_token_expirado():
    viejo = jwt.encode({"sub": "admin", "jti": "2", "exp": 1}, config.JWT_SECRET, algorithm="HS256")
    assert security.leer_token(viejo) is None


def test_token_revocado():
    token = security.crear_token("admin", "admin")
    security.revocar(token)
    assert security.leer_token(token) is None


def test_bloqueo_por_intentos():
    clave = "1.2.3.4|prueba"
    security.limpiar_fallos(clave)
    for _ in range(security.MAX_FALLOS):
        assert security.segundos_de_bloqueo(clave) == 0
        security.registrar_fallo(clave)
    assert security.segundos_de_bloqueo(clave) > 0
    security.limpiar_fallos(clave)
    assert security.segundos_de_bloqueo(clave) == 0
