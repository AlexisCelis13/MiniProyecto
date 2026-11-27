const G = Graficas;
const $ = (id) => document.getElementById(id);

let socketActual = null;
let eventosVistos = [];
let ultimoTotalVivo = null;
let ultimaCuarentena = null;

/* ---------------------------------------------------------------- formato */
function num(x, dec = 0) {
  if (x === null || x === undefined) return "–";
  return Number(x).toLocaleString("es-MX", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function formatearFechaHora(iso) {
  const f = iso ? new Date(iso) : new Date();
  return f.toLocaleDateString("es-MX", { day: "2-digit", month: "short", year: "numeric" }) +
    " · " + f.toLocaleTimeString("es-MX");
}

function estadoPastilla(idContenedor, idTexto, estado, texto) {
  const el = $(idContenedor);
  if (el) el.dataset.estado = estado;
  const tx = $(idTexto);
  if (tx) tx.textContent = texto;
}

/* ---------------------------------------------------------------- sesión */
async function cargarSesion() {
  const resp = await fetch("/auth/me", { credentials: "same-origin" });
  if (resp.status === 401) { window.location.href = "/login"; return false; }
  const u = await resp.json();
  $("usuario").textContent = u.username;
  $("rol").textContent = u.rol;
  $("rol").hidden = false;
  return true;
}

$("salir").addEventListener("click", async () => {
  await fetch("/auth/logout", { method: "POST", credentials: "same-origin" });
  window.location.href = "/login";
});

/* ------------------------------------------------ navegación lateral A-F */
function iniciarIndice() {
  const enlaces = Array.from(document.querySelectorAll("#menu-indice a"));
  const secciones = Array.from(document.querySelectorAll(".bloque-seccion"));
  const mapa = new Map(enlaces.map((a) => [a.getAttribute("href").slice(1), a]));

  function mostrarApartado(id) {
    const destino = mapa.has(id) ? id : "sec-resumen";
    secciones.forEach((s) => s.classList.toggle("activo", s.id === destino));
    const enl = mapa.get(destino);
    enlaces.forEach((x) => x.classList.toggle("activo", x === enl));
    const migaLetra = $("miga-letra");
    migaLetra.textContent = enl.dataset.letra || "A";
    migaLetra.className = `letra-indice ${enl.dataset.clase || "letra-a"}`;
    $("miga-seccion").textContent = enl.dataset.nombre || "Resumen";
  }

  enlaces.forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      const id = a.getAttribute("href").slice(1);
      mostrarApartado(id);
      history.replaceState(null, "", "#" + id);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  const inicial = location.hash ? location.hash.slice(1) : "sec-resumen";
  mostrarApartado(inicial);
}

/* --------------------------------------------------- consultas REST */
const HISTORICOS = [
  {
    titulo: "Usuarios por estatus",
    sub: "Salud de retención del padrón comunitario.",
    ruta: "/api/v1/historico/usuarios-por-estatus",
    dibujar: (d) => G.dona(d, (x) => G.COLOR_ESTATUS[x.nombre] || G.PALETA[6],
      { centro: "usuarios", etiqueta: "Usuarios por estatus" }),
  },
  {
    titulo: "Usuarios por canal principal",
    sub: "Plataforma declarada como canal primario por cada miembro.",
    ruta: "/api/v1/historico/usuarios-por-canal",
    dibujar: (d) => G.barrasVerticales(d,
      { color: (x) => G.COLOR_CANAL[x.nombre] || G.PALETA[6], etiqueta: "Usuarios por canal" }),
  },
  {
    titulo: "Estatus dentro de cada canal",
    sub: "Proporción al 100 % de activos, en riesgo e inactivos por canal.",
    ruta: "/api/v1/historico/estatus-por-canal",
    dibujar: (d) => G.apiladas(d),
  },
  {
    titulo: "Usuarios por rango de edad",
    sub: "Estructura demográfica en los cuatro tramos válidos.",
    ruta: "/api/v1/historico/usuarios-por-rango-edad",
    dibujar: (d) => G.barrasVerticales(d, { color: () => "#60a5fa", etiqueta: "Usuarios por rango de edad" }),
  },
];

async function pedir(ruta) {
  const t0 = performance.now();
  const resp = await fetch(ruta, { credentials: "same-origin" });
  if (resp.status === 401) { window.location.href = "/login"; throw new Error("sin sesión"); }
  const datos = resp.ok ? await resp.json() : null;
  return {
    datos,
    estado: resp.status,
    texto: resp.statusText,
    ms: Math.round(performance.now() - t0),
    hora: new Date(),
  };
}

function lineaPeticion(ruta, r) {
  const clase = r.estado >= 200 && r.estado < 300 ? "ok" : "mal";
  return `GET ${G.esc(ruta)} · <span class="${clase}">${r.estado} ${G.esc(r.texto || "OK")}</span> · ${r.ms} ms · ${r.hora.toLocaleTimeString("es-MX")}`;
}

function sincronizarResumenCuarentena() {
  if (ultimaCuarentena === null) return;
  const validas = ultimoTotalVivo !== null ? ultimoTotalVivo : 0;
  const rev = validas + ultimaCuarentena;
  const tasa = rev ? ((ultimaCuarentena / rev) * 100).toFixed(1) + "%" : "0.0%";
  $("q-resumen-cuarentena").textContent = num(ultimaCuarentena);
  $("q-resumen-tasa").textContent = tasa;
  $("q-validas").textContent = num(validas);
  $("q-revisadas").textContent = num(rev);
  $("q-tasa").textContent = tasa;
}

async function cargarCalidadYPrivacidad() {
  const pCalidad = pedir("/api/v1/historico/calidad-datos").then((r) => {
    $("q-req").innerHTML = lineaPeticion("/api/v1/historico/calidad-datos", r);
    if (!r.datos) return;
    const d = r.datos;
    ultimaCuarentena = d.en_cuarentena;
    if (ultimoTotalVivo === null) ultimoTotalVivo = d.interacciones_validas;
    $("q-cuarentena").textContent = num(d.en_cuarentena);
    sincronizarResumenCuarentena();

    $("q-motivos").innerHTML = G.barras(d.motivos, {
      izq: 165,
      color: () => "#fb7185",
      etiqueta: "Motivos de rechazo en cuarentena",
    });

    $("q-bitacora").innerHTML = `
      <table class="tabla-datos">
        <thead>
          <tr>
            <th>#</th>
            <th>Archivo origen</th>
            <th class="num">Recibidos</th>
            <th class="num">Aceptados</th>
            <th class="num">Transformados</th>
            <th class="num">Rechazados</th>
          </tr>
        </thead>
        <tbody>
          ${d.bitacora.map((b) => `
            <tr>
              <td>${b.id_ejecucion}</td>
              <td><code>${G.esc(b.archivo)}</code></td>
              <td class="num">${num(b.recibidos)}</td>
              <td class="num"><b>${num(b.aceptados)}</b></td>
              <td class="num">${num(b.transformados)}</td>
              <td class="num">${num(b.rechazados)}</td>
            </tr>`).join("")}
        </tbody>
      </table>`;
  });

  const pPrivacidad = pedir("/api/v1/historico/privacidad").then((r) => {
    $("p-req").innerHTML = lineaPeticion("/api/v1/historico/privacidad", r);
    if (!r.datos) return;
    const d = r.datos;
    const fugas = d.fugas_usuarios + d.fugas_interacciones;
    $("p-si").textContent = num(d.usuarios_con_consentimiento);
    $("p-si-pct").textContent = `${num(d.pct_consentimiento, 1)} % del padrón autorizó ubicación`;
    $("p-no").textContent = num(d.usuarios_sin_consentimiento);
    $("p-inter-no").textContent = `${num(d.interacciones_sin_consentimiento)} de ${num(d.interacciones_total)}`;
    $("p-fugas").textContent = num(fugas);

    const sello = $("p-sello");
    sello.dataset.fuga = fugas > 0 ? "true" : "false";
    $("p-sello-titulo").textContent = fugas === 0
      ? "✓ Cumplimiento verificado: 0 ubicaciones ni coordenadas expuestas sin consentimiento"
      : "⚠ Atención: se detectaron registros sin consentimiento con ubicación no nula";
    $("p-sello-detalle").textContent =
      `Usuarios "no": ${num(d.usuarios_sin_consentimiento)} (fugas: ${d.fugas_usuarios}) · Interacciones de "no": ${num(d.interacciones_sin_consentimiento)} (fugas: ${d.fugas_interacciones})`;

    $("p-dona").innerHTML = G.dona([
      { nombre: "Con consentimiento (sí)", total: d.usuarios_con_consentimiento },
      { nombre: "Sin consentimiento (no)", total: d.usuarios_sin_consentimiento },
    ], (x, i) => (i === 0 ? "#10b981" : "#a78bfa"), { centro: "usuarios", etiqueta: "Consentimiento de datos" });
  });

  const pCiudades = pedir("/api/v1/historico/usuarios-por-ciudad").then((r) => {
    $("p-ciudades-req").innerHTML = lineaPeticion("/api/v1/historico/usuarios-por-ciudad", r);
    $("p-ciudades").innerHTML = r.datos
      ? G.barras(r.datos, { izq: 136, color: () => "#22d3ee", etiqueta: "Ciudades con más usuarios" })
      : '<p class="vacio">No se pudo cargar ciudades.</p>';
  });

  await Promise.all([pCalidad, pPrivacidad, pCiudades]);
}

function prepararRejillaHistorico() {
  const rejilla = $("rejilla-historico");
  if (rejilla.children.length) return;
  HISTORICOS.forEach((h, i) => {
    rejilla.insertAdjacentHTML("beforeend",
      `<section class="panel">
         <h3>${G.esc(h.titulo)}</h3>
         <p class="panel-sub">${G.esc(h.sub)}</p>
         <div class="grafica" id="hg-${i}"><p class="vacio">Cargando...</p></div>
         <p class="peticion" id="hp-${i}"></p>
       </section>`);
  });
}

async function cargarHistorico() {
  prepararRejillaHistorico();
  estadoPastilla("estado-api", "estado-api-texto", "reconectando", "Consultando datos...");

  try {
    const resumen = pedir("/api/v1/historico/resumen").then((r) => {
      $("h-resumen-req").innerHTML = lineaPeticion("/api/v1/historico/resumen", r);
      if (!r.datos) return;
      const d = r.datos;
      const pct = (x) => (d.total ? ((x / d.total) * 100).toFixed(1) : "0.0") + "%";
      $("h-usuarios").textContent = num(d.total);
      $("h-activos").textContent = num(d.activos);
      $("h-activos-sub").textContent = `${pct(d.activos)} del padrón total`;
      $("h-riesgo").textContent = `${num(d.en_riesgo)} (${pct(d.en_riesgo)})`;
      $("h-inactivos").textContent = `${num(d.inactivos)} (${pct(d.inactivos)})`;
      $("h-artistas").textContent = `${num(d.artistas)} (${pct(d.artistas)})`;
    });

    const mapaActivos = pedir("/api/v1/historico/mapa-activos").then((r) => {
      $("h-mapa-req").innerHTML = lineaPeticion("/api/v1/historico/mapa-activos", r);
      $("h-mapa-activos").innerHTML = r.datos
        ? G.mapaActivos(r.datos)
        : '<p class="vacio">No se pudo cargar el mapa de activos.</p>';
    });

    const graficas = HISTORICOS.map(async (h, i) => {
      try {
        const r = await pedir(h.ruta);
        $("hp-" + i).innerHTML = lineaPeticion(h.ruta, r);
        $("hg-" + i).innerHTML = r.datos ? h.dibujar(r.datos) : '<p class="vacio">No se pudo cargar esta gráfica.</p>';
      } catch (e) {
        if (e.message !== "sin sesión") {
          $("hg-" + i).innerHTML = '<p class="vacio">No se pudo conectar con la API.</p>';
        }
      }
    });

    await Promise.all([resumen, mapaActivos, cargarCalidadYPrivacidad(), ...graficas]);
    estadoPastilla("estado-api", "estado-api-texto", "ok", "Datos disponibles");
  } catch (e) {
    if (e.message !== "sin sesión") {
      estadoPastilla("estado-api", "estado-api-texto", "error", "Error en API REST");
    }
  }
}

/* ------------------------------------------------ tiempo real (WebSocket) */
function pintarIndicadores(ind) {
  ultimoTotalVivo = ind.total;
  $("k-total").textContent = num(ind.total);
  $("k-usuarios").textContent = num(ind.usuarios_unicos);
  $("k-sentimiento").textContent = ind.sentimiento_promedio === null ? "–"
    : (ind.sentimiento_promedio > 0 ? "+" : "") + num(ind.sentimiento_promedio, 3);
  $("k-negativas").textContent = ind.pct_negativas === null ? "–" : num(ind.pct_negativas, 1) + "%";
  $("k-reacciones-sub").textContent = `Reacciones / inter.: ${num(ind.reacciones_promedio, 2)} (total ${num(ind.reacciones_total)})`;
  $("actualizado-en").textContent = `Actualizado ${formatearFechaHora(ind.generado_en)}`;
  sincronizarResumenCuarentena();

  if (ind.por_dia) {
    $("v-dia").innerHTML = G.serieDiaria(ind.por_dia, { etiqueta: "Actividad válida por día" });
  }
  $("v-canal").innerHTML = G.barras(ind.por_canal, {
    izq: 88,
    color: (x) => G.COLOR_CANAL[x.nombre] || G.PALETA[6],
    extra: (x) => (x.sentimiento_promedio === null || x.sentimiento_promedio === undefined)
      ? "μ –"
      : `μ ${(x.sentimiento_promedio > 0 ? "+" : "") + Number(x.sentimiento_promedio).toFixed(2)}`,
    etiqueta: "Interacciones por canal",
  });
  $("v-tipo").innerHTML = G.dona(ind.por_tipo, (x, i) => G.COLOR_TIPO[i % G.COLOR_TIPO.length],
    { centro: "interacciones", etiqueta: "Tipo de interacción" });
  $("v-sentimiento").innerHTML = G.dona(ind.sentimiento, (x) => G.COLOR_SENTIMIENTO[x.nombre],
    { centro: "interacciones", etiqueta: "Sentimiento" });
  $("v-tema").innerHTML = G.barras(ind.por_tema, { izq: 156, color: () => "#22d3ee", etiqueta: "Temas más comentados" });
  $("v-calor").innerHTML = G.calor(ind.calor);
}

const ETIQUETA_ACCION = { creada: "Creada", modificada: "Modificada", eliminada: "Eliminada" };

function pintarEventos(eventos, nuevo) {
  const lista = $("actividad");
  if (!eventos.length) {
    lista.innerHTML = '<li style="display:block;color:var(--tinta-suave)">Sin cambios en esta sesión aún. Envía POST, PUT, PATCH o DELETE desde Postman y aparecerá aquí al instante.</li>';
    return;
  }
  lista.innerHTML = eventos.map((e, i) => `
    <li class="${nuevo && i === 0 ? "nuevo" : ""}">
      <span class="accion ${G.esc(e.accion)}">${G.esc(ETIQUETA_ACCION[e.accion] || e.accion)}</span>
      <code>${G.esc(e.metodo)} ${G.esc(e.ruta)} → ${G.esc(e.estado_http)}</code>
      <span class="hora">${new Date(e.fecha).toLocaleTimeString("es-MX")}</span>
      <span class="detalle">${G.esc(e.id_interaccion)} · ejecutado por <b>${G.esc(e.usuario)}</b></span>
    </li>`).join("");
}

function recibir(msg) {
  if (msg.tipo === "snapshot") {
    eventosVistos = msg.eventos || [];
    pintarIndicadores(msg.indicadores);
    pintarEventos(eventosVistos, false);
  } else if (msg.tipo === "cambio") {
    eventosVistos = [msg.evento, ...eventosVistos].slice(0, 15);
    pintarIndicadores(msg.indicadores);
    pintarEventos(eventosVistos, true);
    // Actualiza también la auditoría de privacidad y calidad tras altas/bajas.
    cargarCalidadYPrivacidad().catch(() => {});
  }
}

let espera = 1000;
function conectarWS() {
  const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`;
  const socket = new WebSocket(url);
  socketActual = socket;
  socket.onopen = () => {
    espera = 1000;
    estadoPastilla("estado-ws", "estado-ws-texto", "conectado", "Actualizaciones activas");
  };
  socket.onmessage = (e) => { try { recibir(JSON.parse(e.data)); } catch (err) { console.error(err); } };
  socket.onclose = (e) => {
    if (e.code === 1008) { window.location.href = "/login"; return; }
    estadoPastilla("estado-ws", "estado-ws-texto", "reconectando", "Reconectando WS...");
    setTimeout(conectarWS, espera);
    espera = Math.min(espera * 2, 10000);
  };
}

/* ----------------------------------------------------- botón Actualizar */
$("actualizar").addEventListener("click", async () => {
  const btn = $("actualizar");
  btn.disabled = true;
  if (socketActual && socketActual.readyState === WebSocket.OPEN) {
    socketActual.send(JSON.stringify({ accion: "refrescar" }));
  }
  await cargarHistorico();
  btn.disabled = false;
});

/* ---------------------------------------------------------------- inicio */
window.C360 = { pintarIndicadores, pintarEventos, recibir };
iniciarIndice();
cargarSesion().then((ok) => {
  if (!ok) return;
  cargarHistorico();
  conectarWS();
});
