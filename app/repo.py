"""Consultas SQL sobre interacciones. Todo va parametrizado (nada de concatenar valores)."""
from datetime import timedelta

import pymysql

SELECT_BASE = (
    "SELECT i.id_interaccion, i.id_usuario, i.fecha_hora, i.id_canal, c.nombre AS canal, "
    "i.tipo, i.texto, i.id_tema, t.nombre AS tema, i.sentimiento, i.idioma, i.id_ubicacion, "
    "i.dispositivo, i.longitud_texto, i.reacciones_recibidas "
    "FROM interacciones i "
    "JOIN canales c ON c.id_canal = i.id_canal "
    "JOIN temas t ON t.id_tema = i.id_tema"
)

COLUMNAS_ESCRITURA = ["id_usuario", "fecha_hora", "id_canal", "tipo", "texto", "id_tema",
                      "sentimiento", "idioma", "id_ubicacion", "dispositivo",
                      "longitud_texto", "reacciones_recibidas"]


def serializar(fila):
    """Pasa una fila de la base a tipos que JSON entiende."""
    salida = dict(fila)
    salida["fecha_hora"] = fila["fecha_hora"].strftime("%Y-%m-%dT%H:%M:%SZ")
    salida["sentimiento"] = float(fila["sentimiento"])
    return salida


def cargar_catalogos(cx):
    with cx.cursor() as cur:
        cur.execute("SELECT id_canal, nombre FROM canales ORDER BY id_canal")
        canales = {r["id_canal"]: r["nombre"] for r in cur.fetchall()}
        cur.execute("SELECT id_tema, nombre FROM temas ORDER BY id_tema")
        temas = {r["id_tema"]: r["nombre"] for r in cur.fetchall()}
        cur.execute("SELECT id_etiqueta, nombre FROM etiquetas ORDER BY id_etiqueta")
        etiquetas = {r["nombre"]: r["id_etiqueta"] for r in cur.fetchall()}
    return canales, temas, etiquetas


def buscar_usuario_datos(cx, id_usuario):
    with cx.cursor() as cur:
        cur.execute("SELECT id_usuario, id_ubicacion, consentimiento_datos "
                    "FROM usuarios WHERE id_usuario = %s", (id_usuario,))
        return cur.fetchone()


def _adjuntar_etiquetas(cur, filas):
    for f in filas:
        f["etiquetas"] = []
    if not filas:
        return
    ids = [f["id_interaccion"] for f in filas]
    marcas = ",".join(["%s"] * len(ids))
    cur.execute("SELECT ie.id_interaccion, e.nombre FROM interaccion_etiqueta ie "
                "JOIN etiquetas e ON e.id_etiqueta = ie.id_etiqueta "
                f"WHERE ie.id_interaccion IN ({marcas}) ORDER BY e.nombre", ids)
    por_id = {f["id_interaccion"]: f for f in filas}
    for r in cur.fetchall():
        por_id[r["id_interaccion"]]["etiquetas"].append(r["nombre"])


def obtener(cx, id_interaccion):
    with cx.cursor() as cur:
        cur.execute(SELECT_BASE + " WHERE i.id_interaccion = %s", (id_interaccion,))
        fila = cur.fetchone()
        if fila:
            _adjuntar_etiquetas(cur, [fila])
        return fila


def listar(cx, filtros, pagina, limite):
    donde, params = [], []
    if filtros.get("id_usuario"):
        donde.append("i.id_usuario = %s"); params.append(filtros["id_usuario"])
    if filtros.get("id_canal"):
        donde.append("i.id_canal = %s"); params.append(filtros["id_canal"])
    if filtros.get("id_tema"):
        donde.append("i.id_tema = %s"); params.append(filtros["id_tema"])
    if filtros.get("tipo"):
        donde.append("i.tipo = %s"); params.append(filtros["tipo"])
    if filtros.get("desde"):
        donde.append("i.fecha_hora >= %s"); params.append(filtros["desde"])
    if filtros.get("hasta"):   # inclusivo: hasta el final de ese día
        donde.append("i.fecha_hora < %s"); params.append(filtros["hasta"] + timedelta(days=1))
    where = (" WHERE " + " AND ".join(donde)) if donde else ""
    with cx.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM interacciones i" + where, params)
        total = cur.fetchone()["n"]
        cur.execute(SELECT_BASE + where +
                    " ORDER BY i.fecha_hora DESC, i.id_interaccion DESC LIMIT %s OFFSET %s",
                    params + [limite, (pagina - 1) * limite])
        filas = cur.fetchall()
        _adjuntar_etiquetas(cur, filas)
    return total, filas


def _siguiente_id(cur):
    cur.execute("SELECT MAX(id_interaccion) AS m FROM interacciones")
    ultimo = cur.fetchone()["m"]
    return f"I{(int(ultimo[1:]) + 1) if ultimo else 1:07d}"


def insertar(cx, fila, ids_etiquetas):
    """Inserta la interacción y sus etiquetas en una sola transacción. Devuelve el id nuevo."""
    for intento in range(3):
        try:
            with cx.cursor() as cur:
                id_nuevo = _siguiente_id(cur)
                cols = ["id_interaccion"] + COLUMNAS_ESCRITURA
                cur.execute(
                    f"INSERT INTO interacciones ({', '.join(cols)}) "
                    f"VALUES ({', '.join(['%s'] * len(cols))})",
                    [id_nuevo] + [fila[c] for c in COLUMNAS_ESCRITURA])
                if ids_etiquetas:
                    cur.executemany("INSERT INTO interaccion_etiqueta (id_interaccion, id_etiqueta) "
                                    "VALUES (%s, %s)", [(id_nuevo, e) for e in ids_etiquetas])
            cx.commit()
            return id_nuevo
        except pymysql.err.IntegrityError:
            cx.rollback()
            if intento == 2:
                raise


def actualizar(cx, id_interaccion, fila, ids_etiquetas):
    """Actualiza la interacción. ids_etiquetas=None deja las etiquetas como están."""
    try:
        with cx.cursor() as cur:
            sets = ", ".join(f"{c} = %s" for c in COLUMNAS_ESCRITURA)
            cur.execute(f"UPDATE interacciones SET {sets} WHERE id_interaccion = %s",
                        [fila[c] for c in COLUMNAS_ESCRITURA] + [id_interaccion])
            if ids_etiquetas is not None:
                cur.execute("DELETE FROM interaccion_etiqueta WHERE id_interaccion = %s",
                            (id_interaccion,))
                if ids_etiquetas:
                    cur.executemany("INSERT INTO interaccion_etiqueta (id_interaccion, id_etiqueta) "
                                    "VALUES (%s, %s)", [(id_interaccion, e) for e in ids_etiquetas])
        cx.commit()
    except Exception:
        cx.rollback()
        raise


def eliminar(cx, id_interaccion):
    try:
        with cx.cursor() as cur:
            cur.execute("DELETE FROM interaccion_etiqueta WHERE id_interaccion = %s", (id_interaccion,))
            cur.execute("DELETE FROM interacciones WHERE id_interaccion = %s", (id_interaccion,))
        cx.commit()
    except Exception:
        cx.rollback()
        raise
