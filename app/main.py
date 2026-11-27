"""COMMUNITY 360: autenticación, API REST, WebSocket y dashboard."""
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .deps import usuario_actual
from .routes_auth import router as auth_router
from .routes_consulta import router as consulta_router
from .routes_interacciones import router as interacciones_router
from .ws import router as ws_router

app = FastAPI(title="COMMUNITY 360 API", version="1.0.0")

STATIC = config.BASE / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.include_router(auth_router)

# Todos los routers de la API llevan la dependencia de sesión a nivel de router, así que
# ningún endpoint de /api/v1 responde sin un token válido.
api = APIRouter(prefix="/api/v1", tags=["API"], dependencies=[Depends(usuario_actual)])


@api.get("/estado")
def estado(usuario=Depends(usuario_actual)):
    return {"ok": True, "usuario": usuario["username"], "rol": usuario["rol"]}


app.include_router(api)
app.include_router(consulta_router)
app.include_router(interacciones_router)
app.include_router(ws_router)


@app.middleware("http")
async def encabezados_de_seguridad(request: Request, call_next):
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/static/"):
        respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def _hay_sesion(request):
    try:
        usuario_actual(request)
        return True
    except HTTPException:
        return False


@app.get("/health", include_in_schema=False)
def health():
    return {"ok": True}


@app.get("/", include_in_schema=False)
def raiz():
    return RedirectResponse("/dashboard", status_code=303)


@app.get("/login", include_in_schema=False)
def pagina_login(request: Request):
    if _hay_sesion(request):
        return RedirectResponse("/dashboard", status_code=303)
    return FileResponse(STATIC / "login.html", headers={"Cache-Control": "no-store"})


@app.get("/dashboard", include_in_schema=False)
def pagina_dashboard(request: Request):
    if not _hay_sesion(request):
        return RedirectResponse("/login", status_code=303)
    # no-store evita que el botón "atrás" muestre el dashboard después de cerrar sesión
    return FileResponse(STATIC / "dashboard.html", headers={"Cache-Control": "no-store"})
