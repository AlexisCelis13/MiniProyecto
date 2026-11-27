"""Reglas de negocio de una interacción (sin acceso a la base, para poder probarlas solas).

Son las mismas reglas que apliqué en el ETL: la base de TiDB no hace cumplir los CHECK,
así que se validan aquí antes de guardar.
"""
from datetime import datetime, timezone


class ReglaError(Exception):
    def __init__(self, mensajes):
        super().__init__("; ".join(mensajes))
        self.mensajes = mensajes


def _fecha_utc(valor):
    if valor is None:
        return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    if valor.tzinfo is not None:
        valor = valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor.replace(microsecond=0)


def preparar(datos, canales, temas, etiquetas, usuario):
    """Valida `datos` y devuelve (fila_para_guardar, ids_de_etiquetas).

    canales / temas: {id: nombre}. etiquetas: {nombre: id}.
    usuario: la fila de `usuarios` (o None si no existe).
    """
    errores = []

    if usuario is None:
        errores.append(f"El usuario {datos['id_usuario']} no existe")
    if datos["id_canal"] not in canales:
        errores.append(f"El canal {datos['id_canal']} no existe")
    if datos["id_tema"] not in temas:
        errores.append(f"El tema {datos['id_tema']} no existe")

    texto = (datos.get("texto") or "").strip() or None
    if datos["tipo"] == "reaccion" and texto is not None:
        errores.append("Una reacción no lleva texto")
    if datos["tipo"] != "reaccion" and texto is None:
        errores.append(f"El tipo '{datos['tipo']}' necesita texto")

    ids_etiquetas = []
    for nombre in datos.get("etiquetas") or []:
        limpio = nombre.strip().lower()
        if limpio not in etiquetas:
            errores.append(f"La etiqueta '{nombre}' no existe")
        elif etiquetas[limpio] not in ids_etiquetas:
            ids_etiquetas.append(etiquetas[limpio])

    if errores:
        raise ReglaError(errores)

    # Privacidad: la ubicación sale del usuario y solo si dio su consentimiento.
    id_ubicacion = usuario["id_ubicacion"] if usuario["consentimiento_datos"] == "si" else None

    fila = {
        "id_usuario": datos["id_usuario"],
        "fecha_hora": _fecha_utc(datos.get("fecha_hora")),
        "id_canal": datos["id_canal"],
        "tipo": datos["tipo"],
        "texto": texto,
        "id_tema": datos["id_tema"],
        "sentimiento": round(float(datos["sentimiento"]), 2),
        "idioma": datos.get("idioma") or "es",
        "id_ubicacion": id_ubicacion,
        "dispositivo": datos["dispositivo"],
        "longitud_texto": len(texto) if texto else 0,
        "reacciones_recibidas": int(datos.get("reacciones_recibidas") or 0),
    }
    return fila, ids_etiquetas
