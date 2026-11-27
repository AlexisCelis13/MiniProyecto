# COMMUNITY 360 · Fases 3 a 6

Sistema web en FastAPI sobre TiDB Cloud:

- **Fase 3** autenticación (login, hash bcrypt, JWT, rutas protegidas, logout).
- **Fase 4** API REST de interacciones (CRUD con validación) y consultas históricas.
- **Fase 5** WebSocket `/ws` que avisa cada cambio y manda los indicadores recalculados.
- **Fase 6** dashboard en `/dashboard` con indicadores en vivo (WebSocket) e históricos (REST).

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\activate            # en Windows
pip install -r requirements.txt
copy .env.example .env            # y llena tus datos (los mismos de la conexión del ETL)
```

Crear el primer usuario (pide la contraseña por teclado):

```bash
python crear_usuario.py --username admin --rol admin
```

Arrancar el servidor:

```bash
uvicorn app.main:app --reload
```

Abrir http://127.0.0.1:8000 . Sin sesión te manda a `/login`.
La documentación interactiva de la API está en http://127.0.0.1:8000/docs .

## Qué cubre la Fase 3

| Requisito | Dónde está |
|---|---|
| Credenciales validadas contra la base en la nube | `app/routes_auth.py` (`login`) y `app/db.py` |
| Contraseñas con hash seguro | bcrypt, costo 12, en `app/security.py` |
| Sesión o tokens | JWT firmado (HS256) en cookie HttpOnly; también acepta `Authorization: Bearer` |
| Protección de rutas del dashboard | `/dashboard` redirige a `/login` sin sesión válida (`app/main.py`) |
| Validación en los endpoints REST | `usuario_actual` en `app/deps.py`; el router `/api/v1` la exige completa |
| Cierre de sesión | `POST /auth/logout` borra la cookie y revoca el token |
| Credenciales en variables de entorno | `.env` + `app/config.py`; nada en el frontend |


## Endpoints (todos exigen sesión; escribir exige rol `admin`)

| Método | Ruta | Qué hace | Códigos |
|---|---|---|---|
| POST | `/auth/login` | Inicia sesión y devuelve el token | 200, 401, 422, 429 |
| POST | `/auth/logout` | Cierra sesión y revoca el token | 200 |
| GET | `/auth/me` | Usuario de la sesión | 200, 401 |
| GET | `/api/v1/interacciones` | Lista con filtros (`id_usuario`, `id_canal`, `id_tema`, `tipo`, `desde`, `hasta`) y paginación (`pagina`, `limite`) | 200, 401, 422 |
| GET | `/api/v1/interacciones/{id}` | Detalle de una interacción | 200, 401, 404, 422 |
| POST | `/api/v1/interacciones` | Crea una interacción | **201**, 401, 403, 422 |
| PUT | `/api/v1/interacciones/{id}` | Reemplaza todos los campos | 200, 401, 403, 404, 422 |
| PATCH | `/api/v1/interacciones/{id}` | Cambia solo los campos enviados | 200, 401, 403, 404, 422 |
| DELETE | `/api/v1/interacciones/{id}` | Elimina | **204**, 401, 403, 404 |
| GET | `/api/v1/usuarios` y `/api/v1/usuarios/{id}` | Consulta de usuarios (filtros `estatus`, `id_plataforma`, `rango_edad`) | 200, 401, 404 |
| GET | `/api/v1/catalogos` | Canales, temas, etiquetas, tipos y dispositivos válidos | 200 |
| GET | `/api/v1/historico/...` | `resumen`, `usuarios-por-estatus`, `usuarios-por-canal`, `estatus-por-canal`, `usuarios-por-rango-edad`, `usuarios-por-ciudad`, `altas-por-anio`, `intereses` | 200 |
| WS | `/ws` | Tiempo real (cookie de sesión o `Authorization: Bearer`) | — |

Reglas al crear o modificar una interacción (`app/reglas.py`, las mismas del ETL):

- `id_usuario` debe existir; `id_canal`, `id_tema` y las `etiquetas` (por nombre) deben existir en sus catálogos.
- `sentimiento` entre -1 y 1; `tipo` y `dispositivo` de la lista permitida; `reacciones_recibidas` mayor o igual a 0.
- Una `reaccion` no lleva texto; los demás tipos sí lo necesitan (máximo 255 caracteres).
- El servidor genera el `id_interaccion` y calcula `longitud_texto`. Si no se manda `fecha_hora` se usa la actual en UTC.
- **Privacidad:** no se acepta `id_ubicacion`. La ubicación se toma del usuario y solo si su `consentimiento_datos` es "si"; si es "no" se guarda NULL.

## Tiempo real (Fase 5)

Cada POST, PUT, PATCH o DELETE exitoso guarda en la base, recalcula los indicadores desde la tabla
y los manda por `/ws` a todos los dashboards abiertos junto con el evento
(`accion`, `metodo`, `ruta`, `estado_http`, `id_interaccion`, `usuario`, `fecha`).
Mensajes que acepta el servidor: `ping` (responde `pong`) y `refrescar` (manda el estado completo).
Como el cálculo parte siempre de lo que hay en la base, las modificaciones y eliminaciones se reflejan sin arrastrar valores viejos.

Las fórmulas de cada indicador están en `app/indicadores.py` y en el desplegable "Cómo se calculan los indicadores" del dashboard.

## Demostración con Postman

1. Importa `postman/COMMUNITY360.postman_collection.json`.
2. En las variables de la colección escribe tu `usuario` y tu `clave`. Ejecuta **Iniciar sesión** (guarda el token solo).
3. Abre el dashboard en el navegador (`/dashboard`) y déjalo visible junto a Postman.
4. Ejecuta, en orden, las peticiones de la carpeta **2. Interacciones**: Crear (201), Modificar (200), Reemplazar (200), Eliminar (204).
   Tras cada una cambian los números y las gráficas, y aparece una fila en "Cambios recibidos".
5. La carpeta **3. Validaciones** muestra los errores 422, 404, 401 y 403.
6. Para probar el WebSocket directo en Postman: *New → WebSocket*, URL `ws://127.0.0.1:8000/ws`, encabezado `Authorization: Bearer <token>`.
   Al conectar llega el estado completo; escribe `ping` para recibir `pong`.
7. Las gráficas históricas muestran debajo la petición, el código HTTP y la hora de cada consulta (evidencia para el documento).

## Decisiones de seguridad

- Mensaje único de error ("Usuario o contraseña incorrectos") para usuario inexistente,
  inactivo o clave mala, y se hace la comparación bcrypt aunque el usuario no exista,
  para que no se pueda averiguar qué usuarios existen.
- Cada petición vuelve a consultar la base: si desactivas a un usuario (`activo = FALSE`)
  pierde el acceso al instante, y el rol se toma de la base, no del token.
- Después de 5 intentos fallidos desde la misma IP con el mismo usuario hay un bloqueo de 15 minutos.
- La cookie es `HttpOnly` (el JavaScript no puede leerla) y `SameSite=Lax`. Con HTTPS pon `COOKIE_SECURE=true`.
- `JWT_SECRET` es obligatorio y debe tener 32 caracteres o más.

## Limitaciones (para mencionarlas en el documento)

- La lista de tokens revocados y el contador de intentos viven en memoria: se reinician
  si se reinicia el servidor y solo funcionan con un proceso (no con varios workers).
  Para producción real irían en una tabla o en Redis.
- Los tokens duran `JWT_MINUTOS` (60 por defecto) y no se renuevan solos.

## Pruebas automáticas

```bash
pytest -v
```

No usan la base real: simulan `usuarios_sistema` y las interacciones en memoria.
Cubren seguridad, reglas de validación, indicadores y los endpoints (201, 204, 401, 403, 404, 422).

## Pruebas manuales con Postman (evidencia para el PDF)

1. `POST http://127.0.0.1:8000/auth/login` con body JSON `{"username": "admin", "password": "..."}` → 200 y `access_token`.
2. `GET http://127.0.0.1:8000/api/v1/estado` sin token → 401.
3. El mismo `GET` con `Authorization: Bearer <token>` → 200.
4. `POST http://127.0.0.1:8000/auth/logout` con el token → 200, y al repetir el paso 3 → 401.
5. Contraseña incorrecta → 401. Cinco veces seguidas → 429.
6. En el navegador: abrir `/dashboard` sin sesión → te manda a `/login`.
7. En TiDB Cloud: `SELECT username, rol, activo, LEFT(password_hash, 7) FROM usuarios_sistema;`
   (muestra el prefijo `$2b$12$` del hash y nunca la contraseña).
