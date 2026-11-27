import pytest
from fastapi.testclient import TestClient

from app import db, security
from app.main import app

USUARIOS = {
    "admin": {"id_usuario_sistema": 1, "username": "admin", "rol": "admin", "activo": True,
              "password_hash": security.hashear("ClaveSegura123")},
    "inactivo": {"id_usuario_sistema": 2, "username": "inactivo", "rol": "analista", "activo": False,
                 "password_hash": security.hashear("ClaveSegura123")},
}


@pytest.fixture(autouse=True)
def base_falsa(monkeypatch):
    monkeypatch.setattr(db, "buscar_usuario", lambda username: USUARIOS.get(username))
    security._fallos.clear()


@pytest.fixture()
def cliente():
    return TestClient(app, follow_redirects=False)


def entrar(cliente, username="admin", password="ClaveSegura123"):
    return cliente.post("/auth/login", json={"username": username, "password": password})


def test_login_correcto(cliente):
    r = entrar(cliente)
    assert r.status_code == 200
    assert r.json()["usuario"] == {"username": "admin", "rol": "admin"}
    assert "c360_token" in r.cookies
    assert "httponly" in r.headers["set-cookie"].lower()


def test_login_incorrecto_mismo_mensaje(cliente):
    a = entrar(cliente, password="mala-clave-123")
    b = entrar(cliente, username="no-existe")
    c = entrar(cliente, username="inactivo")
    assert a.status_code == b.status_code == c.status_code == 401
    assert a.json() == b.json() == c.json()


def test_endpoint_sin_token(cliente):
    assert cliente.get("/api/v1/estado").status_code == 401
    assert cliente.get("/auth/me").status_code == 401


def test_endpoint_con_bearer(cliente):
    token = entrar(cliente).json()["access_token"]
    limpio = TestClient(app, follow_redirects=False)
    r = limpio.get("/api/v1/estado", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["usuario"] == "admin"


def test_token_basura(cliente):
    r = cliente.get("/api/v1/estado", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


def test_logout_revoca_el_token(cliente):
    token = entrar(cliente).json()["access_token"]
    assert cliente.post("/auth/logout").status_code == 200
    limpio = TestClient(app, follow_redirects=False)
    r = limpio.get("/api/v1/estado", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_usuario_desactivado_pierde_acceso(cliente):
    token = entrar(cliente).json()["access_token"]
    USUARIOS["admin"]["activo"] = False
    try:
        r = TestClient(app).get("/api/v1/estado", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401
    finally:
        USUARIOS["admin"]["activo"] = True


def test_paginas_protegidas(cliente):
    r = cliente.get("/dashboard")
    assert r.status_code == 303 and r.headers["location"] == "/login"
    entrar(cliente)
    assert cliente.get("/dashboard").status_code == 200
    assert cliente.get("/login").status_code == 303   # ya hay sesión


def test_bloqueo_tras_varios_fallos(cliente):
    for _ in range(security.MAX_FALLOS):
        assert entrar(cliente, password="mala-clave-123").status_code == 401
    r = entrar(cliente)   # aunque ahora la clave sea correcta
    assert r.status_code == 429 and "Retry-After" in r.headers


def test_validacion_de_datos(cliente):
    assert cliente.post("/auth/login", json={"username": ""}).status_code == 422
