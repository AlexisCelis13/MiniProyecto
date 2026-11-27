"""Indicadores en tiempo real calculados sobre la tabla `interacciones`.

Definiciones (N = número de interacciones en la base en ese momento):

  total                  N
  usuarios_unicos        cantidad de id_usuario distintos entre las N interacciones
  sentimiento_promedio   S = (1/N) * suma(sentimiento_i), redondeado a 3 decimales
  reacciones_total       R = suma(reacciones_recibidas_i)
  reacciones_promedio    R / N, redondeado a 2 decimales
  pct_negativas          100 * n_neg / N, con interacción negativa si sentimiento <= -0.25
  sentimiento (dona)     positivo si s >= 0.25, negativo si s <= -0.25, neutro en otro caso
  por_canal / por_tema / por_tipo   conteos por categoría; por canal también la media de s
  calor[d][h]            número de interacciones con día de la semana d (lunes = 0) y hora h (UTC)
  por_etiqueta           conteo de filas de interaccion_etiqueta por etiqueta

Todo se recalcula desde la base después de cada alta, cambio o baja, por eso las
modificaciones y eliminaciones quedan reflejadas sin arrastrar valores viejos.
"""
from datetime import datetime, timezone

UMBRAL = 0.25
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
TIPOS = ["mensaje", "comentario", "reaccion", "respuesta_encuesta", "rsvp_evento"]
DISPOSITIVOS = ["Android", "iOS", "Web", "Escritorio"]


def _media(valores, decimales):
    return round(sum(valores) / len(valores), decimales) if valores else None


def calcular(filas, canales, temas, etiquetas_por_id, conteo_etiquetas):
    """filas: lista de dicts con id_usuario, fecha_hora, id_canal, tipo, id_tema,
    sentimiento, reacciones_recibidas y opcionalmente dispositivo. Catálogos: {id: nombre}."""
    n = len(filas)
    sentimientos = [float(f["sentimiento"]) for f in filas]
    reacciones = sum(int(f["reacciones_recibidas"]) for f in filas)
    negativas = sum(1 for s in sentimientos if s <= -UMBRAL)
    positivas = sum(1 for s in sentimientos if s >= UMBRAL)

    por_canal = []
    for id_canal, nombre in sorted(canales.items()):
        s = [float(f["sentimiento"]) for f in filas if f["id_canal"] == id_canal]
        por_canal.append({"id": id_canal, "nombre": nombre, "total": len(s),
                          "sentimiento_promedio": _media(s, 3)})

    por_tema = [{"id": id_tema, "nombre": nombre,
                 "total": sum(1 for f in filas if f["id_tema"] == id_tema)}
                for id_tema, nombre in temas.items()]
    por_tema.sort(key=lambda x: (-x["total"], x["nombre"]))

    por_tipo = [{"nombre": t, "total": sum(1 for f in filas if f["tipo"] == t)} for t in TIPOS]

    por_dispositivo = [{"nombre": d, "total": sum(1 for f in filas if f.get("dispositivo") == d)}
                       for d in DISPOSITIVOS]

    conteo_dias = {}
    matriz = [[0] * 24 for _ in range(7)]
    for f in filas:
        fh = f["fecha_hora"]
        matriz[fh.weekday()][fh.hour] += 1
        clave_dia = fh.strftime("%Y-%m-%d")
        conteo_dias[clave_dia] = conteo_dias.get(clave_dia, 0) + 1
    por_dia = [{"nombre": k, "total": conteo_dias[k]} for k in sorted(conteo_dias)]

    por_etiqueta = [{"id": i, "nombre": etiquetas_por_id[i], "total": conteo_etiquetas.get(i, 0)}
                    for i in sorted(etiquetas_por_id)]
    por_etiqueta.sort(key=lambda x: (-x["total"], x["nombre"]))

    return {
        "generado_en": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": n,
        "usuarios_unicos": len({f["id_usuario"] for f in filas}),
        "sentimiento_promedio": _media(sentimientos, 3),
        "reacciones_total": reacciones,
        "reacciones_promedio": round(reacciones / n, 2) if n else None,
        "pct_negativas": round(100 * negativas / n, 1) if n else None,
        "por_canal": por_canal,
        "por_tipo": por_tipo,
        "por_dispositivo": por_dispositivo,
        "por_dia": por_dia,
        "por_tema": por_tema,
        "sentimiento": [
            {"nombre": "positivo", "total": positivas},
            {"nombre": "neutro", "total": n - positivas - negativas},
            {"nombre": "negativo", "total": negativas},
        ],
        "calor": {"dias": DIAS, "matriz": matriz},
        "por_etiqueta": por_etiqueta,
    }


def obtener():
    """Lee la base y devuelve los indicadores actuales."""
    from . import db
    with db.conexion() as cx, cx.cursor() as cur:
        cur.execute("SELECT id_canal, nombre FROM canales")
        canales = {r["id_canal"]: r["nombre"] for r in cur.fetchall()}
        cur.execute("SELECT id_tema, nombre FROM temas")
        temas = {r["id_tema"]: r["nombre"] for r in cur.fetchall()}
        cur.execute("SELECT id_etiqueta, nombre FROM etiquetas")
        etiquetas = {r["id_etiqueta"]: r["nombre"] for r in cur.fetchall()}
        cur.execute("SELECT id_usuario, fecha_hora, id_canal, tipo, id_tema, sentimiento, "
                    "reacciones_recibidas, dispositivo FROM interacciones")
        filas = cur.fetchall()
        cur.execute("SELECT id_etiqueta, COUNT(*) AS total FROM interaccion_etiqueta "
                    "GROUP BY id_etiqueta")
        conteo = {r["id_etiqueta"]: int(r["total"]) for r in cur.fetchall()}
    return calcular(filas, canales, temas, etiquetas, conteo)
