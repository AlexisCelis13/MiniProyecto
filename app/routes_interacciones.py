"""Fase 4: CRUD de interacciones. Lectura para cualquier usuario autenticado,
altas, cambios y bajas solo para el rol admin."""
from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response

from . import db, repo, reglas, ws
from .deps import requiere_rol, usuario_actual
from .schemas import InteraccionActualizar, InteraccionCrear, Tipo

router = APIRouter(prefix="/api/v1/interacciones", tags=["Interacciones"],
                   dependencies=[Depends(usuario_actual)])

RUTA = "/api/v1/interacciones"
IdInteraccion = Annotated[str, Path(pattern=r"^I\d{7}$", description="Ejemplo: I0001825")]

CAMPOS_EDITABLES = ["id_usuario", "id_canal", "id_tema", "tipo", "texto", "sentimiento",
                    "idioma", "dispositivo", "reacciones_recibidas", "etiquetas", "fecha_hora"]


def _validar(cx, datos):
    canales, temas, etiquetas = repo.cargar_catalogos(cx)
    usuario = repo.buscar_usuario_datos(cx, datos["id_usuario"])
    try:
        return reglas.preparar(datos, canales, temas, etiquetas, usuario)
    except reglas.ReglaError as e:
        raise HTTPException(status_code=422, detail=e.mensajes)


def _o_404(fila, id_interaccion):
    if fila is None:
        raise HTTPException(status_code=404, detail=f"La interacción {id_interaccion} no existe")
    return fila


@router.get("")
def listar(
    pagina: int = Query(1, ge=1),
    limite: int = Query(50, ge=1, le=200),
    id_usuario: Optional[str] = Query(None, pattern=r"^U\d{6}$"),
    id_canal: Optional[int] = Query(None, ge=1),
    id_tema: Optional[int] = Query(None, ge=1),
    tipo: Optional[Tipo] = None,
    desde: Optional[date] = None,
    hasta: Optional[date] = None,
):
    if desde and hasta and desde > hasta:
        raise HTTPException(status_code=422, detail="'desde' no puede ser posterior a 'hasta'")
    filtros = dict(id_usuario=id_usuario, id_canal=id_canal, id_tema=id_tema,
                   tipo=tipo, desde=desde, hasta=hasta)
    with db.conexion() as cx:
        total, filas = repo.listar(cx, filtros, pagina, limite)
    return {"total": total, "pagina": pagina, "limite": limite,
            "datos": [repo.serializar(f) for f in filas]}


@router.get("/{id_interaccion}")
def detalle(id_interaccion: IdInteraccion):
    with db.conexion() as cx:
        fila = _o_404(repo.obtener(cx, id_interaccion), id_interaccion)
    return repo.serializar(fila)


@router.post("", status_code=201)
def crear(datos: InteraccionCrear, response: Response, admin=Depends(requiere_rol("admin"))):
    with db.conexion() as cx:
        fila, ids_etiquetas = _validar(cx, datos.model_dump())
        id_nuevo = repo.insertar(cx, fila, ids_etiquetas)
        creada = repo.obtener(cx, id_nuevo)
    response.headers["Location"] = f"{RUTA}/{id_nuevo}"
    ws.anunciar_cambio("creada", id_nuevo, admin["username"], "POST", RUTA, 201)
    return repo.serializar(creada)


@router.put("/{id_interaccion}")
def reemplazar(datos: InteraccionCrear, id_interaccion: IdInteraccion,
               admin=Depends(requiere_rol("admin"))):
    """Reemplaza todos los campos editables (las etiquetas también se reemplazan)."""
    with db.conexion() as cx:
        _o_404(repo.obtener(cx, id_interaccion), id_interaccion)
        fila, ids_etiquetas = _validar(cx, datos.model_dump())
        repo.actualizar(cx, id_interaccion, fila, ids_etiquetas)
        nueva = repo.obtener(cx, id_interaccion)
    ws.anunciar_cambio("modificada", id_interaccion, admin["username"], "PUT",
                       f"{RUTA}/{id_interaccion}", 200)
    return repo.serializar(nueva)


@router.patch("/{id_interaccion}")
def modificar(datos: InteraccionActualizar, id_interaccion: IdInteraccion,
              admin=Depends(requiere_rol("admin"))):
    """Cambia solo los campos enviados."""
    cambios = datos.model_dump(exclude_unset=True)
    if not cambios:
        raise HTTPException(status_code=422, detail="No se envió ningún campo para modificar")
    with db.conexion() as cx:
        actual = _o_404(repo.obtener(cx, id_interaccion), id_interaccion)
        combinado = {c: actual[c] for c in CAMPOS_EDITABLES}
        combinado.update(cambios)
        fila, ids_etiquetas = _validar(cx, combinado)
        repo.actualizar(cx, id_interaccion, fila, ids_etiquetas if "etiquetas" in cambios else None)
        nueva = repo.obtener(cx, id_interaccion)
    ws.anunciar_cambio("modificada", id_interaccion, admin["username"], "PATCH",
                       f"{RUTA}/{id_interaccion}", 200)
    return repo.serializar(nueva)


@router.delete("/{id_interaccion}", status_code=204)
def eliminar(id_interaccion: IdInteraccion, admin=Depends(requiere_rol("admin"))):
    with db.conexion() as cx:
        _o_404(repo.obtener(cx, id_interaccion), id_interaccion)
        repo.eliminar(cx, id_interaccion)
    ws.anunciar_cambio("eliminada", id_interaccion, admin["username"], "DELETE",
                       f"{RUTA}/{id_interaccion}", 204)
    return Response(status_code=204)
