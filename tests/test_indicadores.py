from datetime import datetime

from app import indicadores

CANALES = {1: "Telegram", 2: "Facebook"}
TEMAS = {1: "arte", 2: "musica"}
ETIQUETAS = {1: "arte", 2: "aviso"}


def fila(usuario, fecha, canal, tipo, tema, s, r):
    return {"id_usuario": usuario, "fecha_hora": fecha, "id_canal": canal, "tipo": tipo,
            "id_tema": tema, "sentimiento": s, "reacciones_recibidas": r}


# 2026-11-02 es lunes, 2026-11-04 es miércoles
FILAS = [
    fila("U000001", datetime(2026, 11, 2, 10, 5), 1, "mensaje", 1, 0.80, 4),
    fila("U000001", datetime(2026, 11, 2, 10, 50), 1, "comentario", 1, -0.50, 0),
    fila("U000002", datetime(2026, 11, 4, 23, 0), 2, "reaccion", 2, 0.10, 2),
    fila("U000003", datetime(2026, 11, 4, 23, 30), 2, "mensaje", 2, -0.25, 6),
]


def calcular(filas=FILAS):
    return indicadores.calcular(filas, CANALES, TEMAS, ETIQUETAS, {1: 3, 2: 1})


def test_totales_y_promedios():
    r = calcular()
    assert r["total"] == 4
    assert r["usuarios_unicos"] == 3
    assert r["sentimiento_promedio"] == round((0.8 - 0.5 + 0.1 - 0.25) / 4, 3)
    assert r["reacciones_total"] == 12
    assert r["reacciones_promedio"] == 3.0


def test_clasificacion_de_sentimiento():
    # positivo: 0.80 | negativo: -0.50 y -0.25 (< 0) | neutro: 0.10 (0 <= s < 0.25)
    r = calcular()
    assert {x["nombre"]: x["total"] for x in r["sentimiento"]} == {"positivo": 1, "neutro": 1, "negativo": 2}
    assert r["pct_negativas"] == 50.0
    cero = calcular([fila("U000001", datetime(2026, 11, 2, 10, 5), 1, "mensaje", 1, 0.0, 0)])
    assert {x["nombre"]: x["total"] for x in cero["sentimiento"]} == {"positivo": 0, "neutro": 1, "negativo": 0}


def test_por_canal_tipo_y_tema():
    r = calcular()
    assert [(c["nombre"], c["total"]) for c in r["por_canal"]] == [("Telegram", 2), ("Facebook", 2)]
    assert r["por_canal"][0]["sentimiento_promedio"] == 0.15
    assert {t["nombre"]: t["total"] for t in r["por_tipo"]}["mensaje"] == 2
    assert {t["nombre"]: t["total"] for t in r["por_tipo"]}["rsvp_evento"] == 0
    assert sum(t["total"] for t in r["por_tema"]) == 4


def test_mapa_de_calor():
    m = calcular()["calor"]["matriz"]
    assert m[0][10] == 2          # lunes 10 h
    assert m[2][23] == 2          # miércoles 23 h
    assert sum(sum(f) for f in m) == 4


def test_etiquetas_ordenadas():
    r = calcular()["por_etiqueta"]
    assert (r[0]["nombre"], r[0]["total"]) == ("arte", 3)


def test_baja_y_modificacion_se_reflejan():
    # Al quitar una fila o cambiar un valor, el resultado cambia (no se arrastra nada)
    sin_una = calcular(FILAS[:-1])
    assert sin_una["total"] == 3 and sin_una["reacciones_total"] == 6
    cambiada = [dict(FILAS[0], sentimiento=-0.9)] + FILAS[1:]
    assert calcular(cambiada)["pct_negativas"] == 75.0


def test_sin_datos_no_revienta():
    r = calcular([])
    assert r["total"] == 0 and r["sentimiento_promedio"] is None and r["pct_negativas"] is None
    assert r["por_dia"] == []


def test_serie_por_dia_y_dispositivos():
    con_disp = [dict(FILAS[0], dispositivo="Web"), dict(FILAS[2], dispositivo="Android")]
    r = calcular(con_disp)
    assert r["por_dia"] == [{"nombre": "2026-11-02", "total": 1}, {"nombre": "2026-11-04", "total": 1}]
    por_d = {d["nombre"]: d["total"] for d in r["por_dispositivo"]}
    assert por_d["Web"] == 1 and por_d["Android"] == 1 and por_d["iOS"] == 0
