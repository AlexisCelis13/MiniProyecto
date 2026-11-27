"""Fase 4: consultas de solo lectura. Usuarios, catálogos y datos históricos para el dashboard."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from . import db, repo
from .deps import usuario_actual

router = APIRouter(prefix="/api/v1", tags=["Consultas"], dependencies=[Depends(usuario_actual)])


def _filas(sql, params=None):
    with db.conexion() as cx, cx.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _conteos(filas):
    return [{"nombre": f["nombre"], "total": int(f["total"])} for f in filas]


# ----------------------------------------------------------------- catálogos
@router.get("/catalogos")
def catalogos():
    with db.conexion() as cx:
        canales, temas, etiquetas = repo.cargar_catalogos(cx)
    return {
        "canales": [{"id": i, "nombre": n} for i, n in canales.items()],
        "temas": [{"id": i, "nombre": n} for i, n in temas.items()],
        "etiquetas": [{"id": i, "nombre": n} for n, i in etiquetas.items()],
        "tipos": ["mensaje", "comentario", "reaccion", "respuesta_encuesta", "rsvp_evento"],
        "dispositivos": ["Android", "iOS", "Web", "Escritorio"],
    }


# ------------------------------------------------------------------ usuarios
# La latitud y la longitud solo salen si el usuario dio su consentimiento. En la base ya
# están en NULL para los demás; el CASE es una segunda barrera por si algún día no lo estuvieran.
SELECT_USUARIOS = (
    "SELECT u.id_usuario, u.alias, u.fecha_ingreso, u.rango_edad, u.especie_fursona, "
    "u.interes_principal, c.nombre AS plataforma, u.es_artista, u.mensajes_30d, "
    "u.reacciones_30d, u.eventos_asistidos, u.comisiones_compradas, u.sentimiento_promedio, "
    "u.ultima_actividad, u.estatus, u.consentimiento_datos, "
    "CASE WHEN u.consentimiento_datos = 'si' THEN ub.ciudad END AS ciudad, "
    "CASE WHEN u.consentimiento_datos = 'si' THEN u.latitud END AS latitud, "
    "CASE WHEN u.consentimiento_datos = 'si' THEN u.longitud END AS longitud "
    "FROM usuarios u JOIN canales c ON c.id_canal = u.id_plataforma "
    "LEFT JOIN ubicaciones ub ON ub.id_ubicacion = u.id_ubicacion"
)


def _usuario_json(f):
    salida = dict(f)
    salida["fecha_ingreso"] = f["fecha_ingreso"].isoformat()
    salida["ultima_actividad"] = f["ultima_actividad"].isoformat()
    salida["es_artista"] = bool(f["es_artista"])
    salida["sentimiento_promedio"] = float(f["sentimiento_promedio"])
    for c in ("latitud", "longitud"):
        if salida[c] is not None:
            salida[c] = float(salida[c])
    return salida


@router.get("/usuarios")
def listar_usuarios(
    pagina: int = Query(1, ge=1),
    limite: int = Query(50, ge=1, le=200),
    estatus: Optional[str] = Query(None, pattern=r"^(activo|en_riesgo|inactivo)$"),
    id_plataforma: Optional[int] = Query(None, ge=1),
    rango_edad: Optional[str] = Query(None, pattern=r"^(18-24|25-31|32-38|39\+)$"),
):
    donde, params = [], []
    if estatus:
        donde.append("u.estatus = %s"); params.append(estatus)
    if id_plataforma:
        donde.append("u.id_plataforma = %s"); params.append(id_plataforma)
    if rango_edad:
        donde.append("u.rango_edad = %s"); params.append(rango_edad)
    where = (" WHERE " + " AND ".join(donde)) if donde else ""
    total = _filas("SELECT COUNT(*) AS n FROM usuarios u" + where, params)[0]["n"]
    filas = _filas(SELECT_USUARIOS + where + " ORDER BY u.id_usuario LIMIT %s OFFSET %s",
                   params + [limite, (pagina - 1) * limite])
    return {"total": total, "pagina": pagina, "limite": limite,
            "datos": [_usuario_json(f) for f in filas]}


@router.get("/usuarios/{id_usuario}")
def detalle_usuario(id_usuario: str = Path(pattern=r"^U\d{6}$")):
    filas = _filas(SELECT_USUARIOS + " WHERE u.id_usuario = %s", (id_usuario,))
    if not filas:
        raise HTTPException(status_code=404, detail=f"El usuario {id_usuario} no existe")
    return _usuario_json(filas[0])


# ----------------------------------------------------------------- históricos
@router.get("/historico/resumen")
def resumen():
    u = _filas("SELECT COUNT(*) AS total, SUM(estatus = 'activo') AS activos, "
               "SUM(estatus = 'en_riesgo') AS en_riesgo, SUM(estatus = 'inactivo') AS inactivos, "
               "SUM(consentimiento_datos = 'si') AS con_consentimiento, "
               "SUM(es_artista) AS artistas FROM usuarios")[0]
    i = _filas("SELECT COUNT(*) AS total FROM interacciones")[0]
    return {**{k: int(v or 0) for k, v in u.items()}, "interacciones": int(i["total"])}


@router.get("/historico/usuarios-por-estatus")
def usuarios_por_estatus():
    return _conteos(_filas("SELECT estatus AS nombre, COUNT(*) AS total FROM usuarios "
                           "GROUP BY estatus ORDER BY total DESC"))


@router.get("/historico/usuarios-por-canal")
def usuarios_por_canal():
    return _conteos(_filas("SELECT c.nombre AS nombre, COUNT(*) AS total FROM usuarios u "
                           "JOIN canales c ON c.id_canal = u.id_plataforma "
                           "GROUP BY c.id_canal, c.nombre ORDER BY c.id_canal"))


@router.get("/historico/estatus-por-canal")
def estatus_por_canal():
    filas = _filas("SELECT c.id_canal, c.nombre AS canal, u.estatus, COUNT(*) AS total "
                   "FROM usuarios u JOIN canales c ON c.id_canal = u.id_plataforma "
                   "GROUP BY c.id_canal, c.nombre, u.estatus ORDER BY c.id_canal")
    por_canal = {}
    for f in filas:
        d = por_canal.setdefault(f["canal"], {"nombre": f["canal"], "activo": 0,
                                              "en_riesgo": 0, "inactivo": 0})
        d[f["estatus"]] = int(f["total"])
    return list(por_canal.values())


@router.get("/historico/usuarios-por-rango-edad")
def usuarios_por_rango_edad():
    return _conteos(_filas("SELECT rango_edad AS nombre, COUNT(*) AS total FROM usuarios "
                           "GROUP BY rango_edad ORDER BY rango_edad"))


@router.get("/historico/usuarios-por-ciudad")
def usuarios_por_ciudad():
    # Solo cuentan usuarios con ubicación, que son los que dieron su consentimiento.
    return _conteos(_filas("SELECT ub.ciudad AS nombre, COUNT(*) AS total FROM usuarios u "
                           "JOIN ubicaciones ub ON ub.id_ubicacion = u.id_ubicacion "
                           "WHERE u.consentimiento_datos = 'si' "
                           "GROUP BY ub.id_ubicacion, ub.ciudad ORDER BY total DESC, ub.ciudad LIMIT 10"))


@router.get("/historico/altas-por-anio")
def altas_por_anio():
    filas = _filas("SELECT YEAR(fecha_ingreso) AS anio, COUNT(*) AS total FROM usuarios "
                   "GROUP BY YEAR(fecha_ingreso) ORDER BY anio")
    return [{"nombre": str(f["anio"]), "total": int(f["total"])} for f in filas]


@router.get("/historico/intereses")
def intereses():
    return _conteos(_filas("SELECT interes_principal AS nombre, COUNT(*) AS total FROM usuarios "
                           "GROUP BY interes_principal ORDER BY total DESC, interes_principal"))


@router.get("/historico/especies")
def especies():
    return _conteos(_filas("SELECT especie_fursona AS nombre, COUNT(*) AS total FROM usuarios "
                           "GROUP BY especie_fursona ORDER BY total DESC, especie_fursona LIMIT 8"))


@router.get("/historico/calidad-datos")
def calidad_datos():
    validas = int(_filas("SELECT COUNT(*) AS n FROM interacciones")[0]["n"])
    cuarentena = int(_filas("SELECT COUNT(*) AS n FROM cuarentena_interacciones")[0]["n"])
    motivos = _conteos(_filas("SELECT motivo_rechazo AS nombre, COUNT(*) AS total "
                              "FROM cuarentena_interacciones GROUP BY motivo_rechazo "
                              "ORDER BY total DESC, motivo_rechazo"))
    corridas = _filas("SELECT id_ejecucion, archivo, fecha_ejecucion, recibidos, aceptados, "
                      "transformados, rechazados FROM bitacora_etl ORDER BY id_ejecucion")
    bitacora = [
        {
            "id_ejecucion": int(c["id_ejecucion"]),
            "archivo": c["archivo"],
            "fecha_ejecucion": c["fecha_ejecucion"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "recibidos": int(c["recibidos"]),
            "aceptados": int(c["aceptados"]),
            "transformados": int(c["transformados"]),
            "rechazados": int(c["rechazados"]),
        }
        for c in corridas
    ]
    revisadas = validas + cuarentena
    return {
        "interacciones_validas": validas,
        "en_cuarentena": cuarentena,
        "total_revisadas": revisadas,
        "tasa_cuarentena": round(100 * cuarentena / revisadas, 1) if revisadas else 0.0,
        "motivos": motivos,
        "bitacora": bitacora,
    }


@router.get("/historico/privacidad")
def privacidad():
    # Solo devuelve conteos agregados y países de quienes sí dieron consentimiento.
    u = _filas(
        "SELECT COUNT(*) AS total, "
        "SUM(consentimiento_datos = 'si') AS con_consentimiento, "
        "SUM(consentimiento_datos = 'no') AS sin_consentimiento, "
        "SUM(consentimiento_datos = 'no' AND "
        "    (id_ubicacion IS NOT NULL OR latitud IS NOT NULL OR longitud IS NOT NULL)) AS fugas_usuarios "
        "FROM usuarios"
    )[0]
    inter = _filas(
        "SELECT COUNT(*) AS total, "
        "SUM(u.consentimiento_datos = 'si') AS con_consentimiento, "
        "SUM(u.consentimiento_datos = 'no') AS sin_consentimiento, "
        "SUM(u.consentimiento_datos = 'no' AND i.id_ubicacion IS NOT NULL) AS fugas_interacciones "
        "FROM interacciones i JOIN usuarios u ON u.id_usuario = i.id_usuario"
    )[0]
    paises = _conteos(_filas(
        "SELECT ub.pais AS nombre, COUNT(*) AS total FROM usuarios u "
        "JOIN ubicaciones ub ON ub.id_ubicacion = u.id_ubicacion "
        "WHERE u.consentimiento_datos = 'si' "
        "GROUP BY ub.pais ORDER BY total DESC, ub.pais"
    ))
    total_u = int(u["total"] or 0)
    con_u = int(u["con_consentimiento"] or 0)
    sin_u = int(u["sin_consentimiento"] or 0)
    return {
        "usuarios_total": total_u,
        "usuarios_con_consentimiento": con_u,
        "usuarios_sin_consentimiento": sin_u,
        "pct_consentimiento": round(100 * con_u / total_u, 1) if total_u else 0.0,
        "fugas_usuarios": int(u["fugas_usuarios"] or 0),
        "interacciones_total": int(inter["total"] or 0),
        "interacciones_con_consentimiento": int(inter["con_consentimiento"] or 0),
        "interacciones_sin_consentimiento": int(inter["sin_consentimiento"] or 0),
        "fugas_interacciones": int(inter["fugas_interacciones"] or 0),
        "paises_con_consentimiento": paises,
    }


@router.get("/historico/mapa-activos")
def mapa_activos():
    # Privacidad: solo se geolocalizan usuarios activos con consentimiento_datos = 'si'.
    resumen = _filas(
        "SELECT COUNT(*) AS total_activos, "
        "SUM(consentimiento_datos = 'si') AS con_consentimiento, "
        "SUM(consentimiento_datos = 'no') AS sin_consentimiento "
        "FROM usuarios WHERE estatus = 'activo'"
    )[0]
    puntos = _filas(
        "SELECT ub.ciudad, ub.pais, COUNT(*) AS activos, "
        "ROUND(AVG(u.latitud), 4) AS lat, ROUND(AVG(u.longitud), 4) AS lon "
        "FROM usuarios u JOIN ubicaciones ub ON ub.id_ubicacion = u.id_ubicacion "
        "WHERE u.estatus = 'activo' AND u.consentimiento_datos = 'si' "
        "AND u.latitud IS NOT NULL AND u.longitud IS NOT NULL "
        "GROUP BY ub.id_ubicacion, ub.ciudad, ub.pais "
        "ORDER BY activos DESC, ub.ciudad"
    )
    return {
        "total_activos": int(resumen["total_activos"] or 0),
        "con_consentimiento": int(resumen["con_consentimiento"] or 0),
        "sin_consentimiento": int(resumen["sin_consentimiento"] or 0),
        "puntos": [
            {
                "ciudad": p["ciudad"],
                "pais": p["pais"],
                "activos": int(p["activos"]),
                "lat": float(p["lat"]),
                "lon": float(p["lon"]),
            }
            for p in puntos
        ],
    }
