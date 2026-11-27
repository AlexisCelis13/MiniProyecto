"""Pruebas de la API de interacciones con una base simulada en memoria (no toca TiDB)."""
from contextlib import contextmanager
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import db, repo, routes_interacciones, security, ws
from app.main import app

USUARIOS_SISTEMA = {
    "admin": {"id_usuario_sistema": 1, "username": "admin", "rol": "admin", "activo": True,
              "password_hash": security.hashear("ClaveSegura123")},
    "analista": {"id_usuario_sistema": 2, "username": "analista", "rol": "analista", "activo": True,
                 "password_hash": security.hashear("ClaveSegura123")},
}
CANALES = {1: "Telegram", 2: "Facebook"}
TEMAS = {1: "arte", 3: "eventos_convenciones"}
ETIQUETAS = {"arte": 1, "evento": 3, "aviso": 2}
USUARIOS = {"U000001": {"id_usuario": "U000001", "id_ubicacion": 20, "consentimiento_datos": "si"},
            "U000002": {"id_usuario": "U000002", "id_ubicacion": None, "consentimiento_datos": "no"}}

NUEVA = {"id_usuario": "U000001", "id_canal": 2, "id_tema": 3, "tipo": "comentario",
         "texto": "¿A qué hora empieza el evento?", "sentimiento": 0.55, "dispositivo": "Web",
         "etiquetas": ["evento", "aviso"]}


@pytest.fixture(autouse=True)
def base_falsa(monkeypatch):
    tabla = {}
    anuncios = []
    nombres_etiqueta = {v: k for k, v in ETIQUETAS.items()}

    @contextmanager
    def conexion():
        yield object()

    def insertar(cx, fila, ids_etiquetas):
        nuevo = f"I{10000 + len(tabla) + 1:07d}"
        tabla[nuevo] = dict(fila, id_interaccion=nuevo,
                            etiquetas=sorted(nombres_etiqueta[i] for i in ids_etiquetas))
        return nuevo

    def obtener(cx, id_interaccion):
        f = tabla.get(id_interaccion)
        if not f:
            return None
        return dict(f, canal=CANALES[f["id_canal"]], tema=TEMAS[f["id_tema"]])

    def actualizar(cx, id_interaccion, fila, ids_etiquetas):
        etiquetas = tabla[id_interaccion]["etiquetas"] if ids_etiquetas is None \
            else sorted(nombres_etiqueta[i] for i in ids_etiquetas)
        tabla[id_interaccion] = dict(fila, id_interaccion=id_interaccion, etiquetas=etiquetas)

    monkeypatch.setattr(security, "_fallos", {})
    monkeypatch.setattr(db, "conexion", conexion)
    monkeypatch.setattr(db, "buscar_usuario", lambda u: USUARIOS_SISTEMA.get(u))
    monkeypatch.setattr(repo, "cargar_catalogos", lambda cx: (CANALES, TEMAS, ETIQUETAS))
    monkeypatch.setattr(repo, "buscar_usuario_datos", lambda cx, u: USUARIOS.get(u))
    monkeypatch.setattr(repo, "insertar", insertar)
    monkeypatch.setattr(repo, "obtener", obtener)
    monkeypatch.setattr(repo, "actualizar", actualizar)
    monkeypatch.setattr(repo, "eliminar", lambda cx, i: tabla.pop(i))
    monkeypatch.setattr(ws, "anunciar_cambio", lambda *a: anuncios.append(a))
    monkeypatch.setattr(routes_interacciones.ws, "anunciar_cambio", lambda *a: anuncios.append(a))
    return {"tabla": tabla, "anuncios": anuncios}


def cliente(usuario="admin"):
    c = TestClient(app)
    token = c.post("/auth/login", json={"username": usuario, "password": "ClaveSegura123"}).json()["access_token"]
    return TestClient(app), {"Authorization": f"Bearer {token}"}


def test_crear_devuelve_201_y_avisa_por_websocket(base_falsa):
    c, h = cliente()
    r = c.post("/api/v1/interacciones", json=NUEVA, headers=h)
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["id_interaccion"] == "I0010001"
    assert r.headers["Location"].endswith("/I0010001")
    assert cuerpo["id_ubicacion"] == 20 and cuerpo["longitud_texto"] == len(NUEVA["texto"])
    assert base_falsa["anuncios"][0][:2] == ("creada", "I0010001")


def test_usuario_sin_consentimiento_no_guarda_ubicacion():
    c, h = cliente()
    r = c.post("/api/v1/interacciones", json=dict(NUEVA, id_usuario="U000002"), headers=h)
    assert r.status_code == 201 and r.json()["id_ubicacion"] is None


@pytest.mark.parametrize("cambio", [
    {"id_usuario": "U999999"}, {"id_canal": 9}, {"sentimiento": 3}, {"tipo": "reaccion"},
    {"texto": None}, {"etiquetas": ["inventada"]}, {"id_ubicacion": 3}, {"dispositivo": "Nokia"},
])
def test_datos_invalidos_dan_422(cambio):
    c, h = cliente()
    assert c.post("/api/v1/interacciones", json=dict(NUEVA, **cambio), headers=h).status_code == 422


def test_analista_puede_leer_pero_no_escribir():
    c, h = cliente("analista")
    assert c.post("/api/v1/interacciones", json=NUEVA, headers=h).status_code == 403
    assert c.delete("/api/v1/interacciones/I0010001", headers=h).status_code == 403


def test_sin_token_da_401():
    c = TestClient(app)
    assert c.post("/api/v1/interacciones", json=NUEVA).status_code == 401
    assert c.get("/api/v1/interacciones/I0010001").status_code == 401


def test_patch_put_y_delete(base_falsa):
    c, h = cliente()
    c.post("/api/v1/interacciones", json=NUEVA, headers=h)
    ruta = "/api/v1/interacciones/I0010001"

    r = c.patch(ruta, json={"sentimiento": -0.8}, headers=h)
    assert r.status_code == 200 and r.json()["sentimiento"] == -0.8
    assert r.json()["etiquetas"] == ["aviso", "evento"]          # no se tocaron

    r = c.put(ruta, json=dict(NUEVA, texto="Reemplazado", etiquetas=["arte"]), headers=h)
    assert r.status_code == 200 and r.json()["texto"] == "Reemplazado" and r.json()["etiquetas"] == ["arte"]

    assert c.delete(ruta, headers=h).status_code == 204
    assert c.get(ruta, headers=h).status_code == 404
    assert [a[0] for a in base_falsa["anuncios"]] == ["creada", "modificada", "modificada", "eliminada"]


def test_patch_vacio_y_recurso_inexistente():
    c, h = cliente()
    assert c.patch("/api/v1/interacciones/I0010001", json={}, headers=h).status_code == 422
    assert c.patch("/api/v1/interacciones/I0010001", json={"sentimiento": 0.1}, headers=h).status_code == 404
    assert c.delete("/api/v1/interacciones/I0010001", headers=h).status_code == 404
    assert c.get("/api/v1/interacciones/ABC", headers=h).status_code == 422
