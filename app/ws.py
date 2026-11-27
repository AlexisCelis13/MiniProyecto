"""Fase 5: WebSocket que avisa los cambios de interacciones y manda los indicadores nuevos."""
import json
import logging
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urlparse

from anyio import from_thread
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from . import indicadores
from .deps import sacar_token, usuario_desde_token

log = logging.getLogger("community360.ws")
router = APIRouter(tags=["WebSocket"])


class Gestor:
    def __init__(self):
        self.conexiones = set()
        self.eventos = deque(maxlen=15)   # últimos cambios, para el panel de actividad

    async def conectar(self, ws):
        self.conexiones.add(ws)

    def desconectar(self, ws):
        self.conexiones.discard(ws)

    async def difundir(self, mensaje):
        for ws in list(self.conexiones):
            try:
                await ws.send_json(mensaje)
            except Exception:
                self.conexiones.discard(ws)


gestor = Gestor()


def anunciar_cambio(accion, id_interaccion, usuario, metodo, ruta, estado_http):
    """Se llama desde los endpoints REST después de guardar en la base.

    Registra el evento y, si hay dashboards abiertos, les manda el evento junto con los
    indicadores recalculados. Si algo falla aquí, la petición REST no se ve afectada.
    """
    evento = {
        "accion": accion,                      # creada | modificada | eliminada
        "id_interaccion": id_interaccion,
        "usuario": usuario,
        "metodo": metodo,
        "ruta": ruta,
        "estado_http": estado_http,
        "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    gestor.eventos.appendleft(evento)
    if not gestor.conexiones:
        return
    try:
        mensaje = {"tipo": "cambio", "evento": evento, "indicadores": indicadores.obtener()}
        from_thread.run(gestor.difundir, mensaje)
    except Exception:
        log.exception("No se pudo difundir el cambio por WebSocket")


def _snapshot():
    return {"tipo": "snapshot", "indicadores": indicadores.obtener(),
            "eventos": list(gestor.eventos)}


def _origen_valido(ws):
    origen = ws.headers.get("origin")
    if not origen:        # Postman y otras herramientas no mandan Origin
        return True
    return urlparse(origen).netloc == ws.headers.get("host")


@router.websocket("/ws")
async def canal_tiempo_real(ws: WebSocket):
    await ws.accept()
    if not _origen_valido(ws):
        await ws.close(code=1008)
        return
    try:
        # Acepta la cookie de sesión (navegador) o el encabezado Authorization (Postman)
        await run_in_threadpool(usuario_desde_token, sacar_token(ws))
    except HTTPException:
        await ws.close(code=1008)
        return

    await gestor.conectar(ws)
    try:
        await ws.send_json(await run_in_threadpool(_snapshot))
        while True:
            texto = await ws.receive_text()
            try:
                accion = json.loads(texto).get("accion")
            except (ValueError, AttributeError):
                accion = texto.strip()
            if accion == "ping":
                await ws.send_json({"tipo": "pong"})
            elif accion == "refrescar":
                await ws.send_json(await run_in_threadpool(_snapshot))
            else:
                await ws.send_json({"tipo": "error",
                                    "mensaje": "Acciones válidas: ping, refrescar"})
    except WebSocketDisconnect:
        pass
    finally:
        gestor.desconectar(ws)
