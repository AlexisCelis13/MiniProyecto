/* Gráficas SVG vectoriales sin librerías externas (tema oscuro de alto contraste). */
const Graficas = (() => {
  const esc = (s) => String(s).replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const bonito = (s) => String(s).replace(/_/g, " ");
  const fmt = (n) => Number(n).toLocaleString("es-MX");

  const PALETA = ["#22d3ee", "#a78bfa", "#10b981", "#f59e0b", "#fb7185", "#60a5fa", "#34d399", "#c084fc"];
  const COLOR_CANAL = {
    "Telegram": "#60a5fa",
    "Facebook": "#22d3ee",
    "Instagram": "#fb7185",
    "TikTok": "#f59e0b",
    "Twitter/X": "#a78bfa",
    "Discord": "#10b981",
  };
  const COLOR_SENTIMIENTO = { positivo: "#10b981", neutro: "#64748b", negativo: "#fb7185" };
  const COLOR_ESTATUS = { activo: "#10b981", en_riesgo: "#f59e0b", inactivo: "#64748b" };
  const COLOR_TIPO = ["#22d3ee", "#a78bfa", "#10b981", "#f59e0b", "#fb7185"];

  function barras(datos, o = {}) {
    if (!datos || !datos.length) return '<p class="vacio">Sin datos disponibles.</p>';
    const colorDe = o.color || (() => PALETA[0]);
    const tieneExtra = Boolean(o.extra);
    const W = 460, fila = 31, izq = o.izq || 148, der = tieneExtra ? 98 : 48, ancho = W - izq - der;
    const max = Math.max(1, ...datos.map((d) => d.total));
    const filas = datos.map((d, i) => {
      const y = i * fila + 4;
      const w = d.total > 0 ? Math.max(3, (d.total / max) * ancho) : 0;
      const textoExtra = tieneExtra ? o.extra(d) : "";
      return `<g><title>${esc(bonito(d.nombre))}: ${fmt(d.total)}${textoExtra ? " · " + esc(textoExtra) : ""}</title>
        <text x="${izq - 10}" y="${y + 17}" text-anchor="end" class="g-et">${esc(bonito(d.nombre))}</text>
        <rect x="${izq}" y="${y + 4}" width="${ancho}" height="18" rx="4" fill="#1b2637"/>
        <rect x="${izq}" y="${y + 4}" width="${w}" height="18" rx="4" fill="${colorDe(d, i)}"/>
        <text x="${izq + ancho + 8}" y="${y + 18}" class="g-val">${fmt(d.total)}</text>
        ${textoExtra ? `<text x="${W - 4}" y="${y + 18}" text-anchor="end" class="g-extra">${esc(textoExtra)}</text>` : ""}</g>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${datos.length * fila + 8}" role="img" aria-label="${esc(o.etiqueta || "Gráfica de barras")}">${filas}</svg>`;
  }

  function barrasVerticales(datos, o = {}) {
    if (!datos || !datos.length) return '<p class="vacio">Sin datos disponibles.</p>';
    const colorDe = o.color || (() => PALETA[0]);
    const W = 460, H = 216, base = H - 32, tope = 26, lado = 14;
    const banda = (W - lado * 2) / datos.length, ancho = Math.min(46, banda * 0.6);
    const max = Math.max(1, ...datos.map((d) => d.total));
    const guias = [0.25, 0.5, 0.75, 1].map((p) => {
      const y = base - p * (base - tope);
      return `<line x1="${lado}" x2="${W - lado}" y1="${y}" y2="${y}" stroke="#233044" stroke-dasharray="3 3"/>`;
    }).join("");
    const cols = datos.map((d, i) => {
      const alto = d.total > 0 ? Math.max(3, (d.total / max) * (base - tope)) : 0;
      const x = lado + i * banda + (banda - ancho) / 2;
      return `<g><title>${esc(bonito(d.nombre))}: ${fmt(d.total)}</title>
        <rect x="${x}" y="${base - alto}" width="${ancho}" height="${alto}" rx="4" fill="${colorDe(d, i)}"/>
        <text x="${x + ancho / 2}" y="${base - alto - 6}" text-anchor="middle" class="g-val">${fmt(d.total)}</text>
        <text x="${x + ancho / 2}" y="${H - 10}" text-anchor="middle" class="g-eje">${esc(bonito(d.nombre))}</text></g>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.etiqueta || "Gráfica de columnas")}">
      ${guias}<line x1="${lado}" x2="${W - lado}" y1="${base}" y2="${base}" stroke="#334663"/>${cols}</svg>`;
  }

  // Serie temporal diaria de interacciones válidas.
  function serieDiaria(datos, o = {}) {
    if (!datos || !datos.length) return '<p class="vacio">Sin actividad diaria registrada.</p>';
    const W = 680, H = 215, izq = 34, der = 14, tope = 22, base = H - 32;
    const utilW = W - izq - der, utilH = base - tope;
    const max = Math.max(1, ...datos.map((d) => d.total));
    const paso = utilW / datos.length;
    const ancho = Math.max(4, Math.min(18, paso * 0.68));
    const pasosY = [0, Math.ceil(max / 2), max];
    const guias = pasosY.map((v) => {
      const y = base - (v / max) * utilH;
      return `<line x1="${izq}" x2="${W - der}" y1="${y}" y2="${y}" stroke="${v ? "#233044" : "#334663"}" ${v ? 'stroke-dasharray="3 3"' : ""}/>
              <text x="${izq - 6}" y="${y + 4}" text-anchor="end" class="g-eje">${fmt(v)}</text>`;
    }).join("");
    const cada = Math.max(1, Math.ceil(datos.length / 7));
    const barrasDia = datos.map((d, i) => {
      const h = d.total > 0 ? Math.max(3, (d.total / max) * utilH) : 0;
      const x = izq + i * paso + (paso - ancho) / 2;
      const mostrarFecha = i === 0 || i === datos.length - 1 || i % cada === 0;
      const corto = d.nombre.slice(5);
      const esPico = d.total === max && max > 0;
      return `<g><title>${esc(d.nombre)}: ${fmt(d.total)} interacciones</title>
        <rect x="${x}" y="${base - h}" width="${ancho}" height="${h}" rx="3"
              fill="${esPico ? "#fb7185" : "#22d3ee"}"/>
        ${esPico ? `<text x="${x + ancho / 2}" y="${base - h - 5}" text-anchor="middle" class="g-val">${fmt(d.total)}</text>` : ""}
        ${mostrarFecha ? `<text x="${x + ancho / 2}" y="${H - 10}" text-anchor="middle" class="g-eje">${esc(corto)}</text>` : ""}</g>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.etiqueta || "Actividad por día")}">${guias}${barrasDia}</svg>`;
  }

  function dona(datos, colorDe, o = {}) {
    const total = datos.reduce((a, d) => a + d.total, 0);
    const R = 60, grosor = 24, c = 2 * Math.PI * R;
    let acum = 0;
    const arcos = total ? datos.map((d, i) => {
      const largo = (d.total / total) * c;
      const s = largo > 0 ? `<circle cx="90" cy="90" r="${R}" fill="none" stroke="${colorDe(d, i)}"
        stroke-width="${grosor}" stroke-dasharray="${largo} ${c - largo}" stroke-dashoffset="${-acum}"
        transform="rotate(-90 90 90)"><title>${esc(bonito(d.nombre))}: ${fmt(d.total)}</title></circle>` : "";
      acum += largo;
      return s;
    }).join("") : `<circle cx="90" cy="90" r="${R}" fill="none" stroke="#233044" stroke-width="${grosor}"/>`;
    const leyenda = datos.map((d, i) => `<li><span class="marca-color" style="background:${colorDe(d, i)}"></span>
      <span>${esc(bonito(d.nombre))}</span><b>${fmt(d.total)}</b>
      <span class="pct">${total ? ((d.total / total) * 100).toFixed(1) : "0.0"}%</span></li>`).join("");
    return `<div class="dona"><svg viewBox="0 0 180 180" role="img" aria-label="${esc(o.etiqueta || "Gráfica de dona")}">
      ${arcos}<text x="90" y="92" class="g-centro">${fmt(total)}</text>
      <text x="90" y="110" class="g-centro-sub">${esc(o.centro || "total")}</text></svg>
      <ul class="leyenda">${leyenda}</ul></div>`;
  }

  // Barras horizontales al 100 %: distribución de estatus dentro de cada canal.
  function apiladas(datos) {
    if (!datos || !datos.length) return '<p class="vacio">Sin datos disponibles.</p>';
    const W = 460, fila = 31, izq = 96, ancho = W - izq - 10;
    const claves = ["activo", "en_riesgo", "inactivo"];
    const filas = datos.map((d, i) => {
      const total = claves.reduce((a, k) => a + (d[k] || 0), 0) || 1;
      let x = izq;
      const y = i * fila + 4;
      const segs = claves.map((k) => {
        const w = ((d[k] || 0) / total) * ancho;
        const g = `<g><title>${esc(d.nombre)} · ${bonito(k)}: ${fmt(d[k] || 0)}</title>
          <rect x="${x}" y="${y + 4}" width="${w}" height="18" fill="${COLOR_ESTATUS[k]}"/>
          ${w > 34 ? `<text x="${x + w / 2}" y="${y + 17}" class="g-dentro">${Math.round(((d[k] || 0) / total) * 100)}%</text>` : ""}</g>`;
        x += w;
        return g;
      }).join("");
      return `<text x="${izq - 8}" y="${y + 17}" text-anchor="end" class="g-et">${esc(d.nombre)}</text>${segs}`;
    }).join("");
    const leyenda = claves.map((k) => `<li><span class="marca-color" style="background:${COLOR_ESTATUS[k]}"></span>${bonito(k)}</li>`).join("");
    return `<svg viewBox="0 0 ${W} ${datos.length * fila + 8}" role="img" aria-label="Estatus de usuarios dentro de cada canal">${filas}</svg>
      <ul class="leyenda leyenda-linea">${leyenda}</ul>`;
  }

  // Mapa de calor: día de la semana (filas) por hora UTC (columnas).
  function calor({ dias, matriz }) {
    const celda = 19, izq = 64, arriba = 6, W = izq + 24 * celda + 6, H = arriba + 7 * celda + 24;
    const max = Math.max(1, ...matriz.flat());
    const mezcla = (t) => {
      const a = [23, 39, 59], b = [34, 211, 238];
      return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(",")})`;
    };
    let celdas = "";
    matriz.forEach((fila, d) => fila.forEach((v, h) => {
      celdas += `<rect x="${izq + h * celda}" y="${arriba + d * celda}" width="${celda - 2}" height="${celda - 2}" rx="3"
        fill="${v ? mezcla(v / max) : "#182231"}"><title>${esc(dias[d])} ${String(h).padStart(2, "0")}:00 UTC: ${fmt(v)}</title></rect>`;
    }));
    const etDias = dias.map((n, d) => `<text x="${izq - 8}" y="${arriba + d * celda + 13}" text-anchor="end" class="g-eje">${esc(n.slice(0, 3))}</text>`).join("");
    let etHoras = "";
    for (let h = 0; h < 24; h += 2) {
      etHoras += `<text x="${izq + h * celda + 8}" y="${H - 6}" text-anchor="middle" class="g-eje">${String(h).padStart(2, "0")}h</text>`;
    }
    return `<div class="calor-envoltura"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Mapa de calor de interacciones por día y hora">${celdas}${etDias}${etHoras}</svg></div>
      <div class="escala"><span>0</span><span class="degradado"></span><span>máx. ${fmt(max)} por celda</span><span style="margin-left:auto">Horario UTC · Lunes a domingo</span></div>`;
  }

  // Mapa geográfico interactivo (zoom, paneo y enfoque por ciudad) para activos con consentimiento.
  function mapaActivos(datos) {
    if (!datos || !datos.puntos || !datos.puntos.length) {
      return '<p class="vacio">No hay usuarios activos con ubicación autorizada.</p>';
    }
    const W = 760, H = 460;
    const minLon = -126, maxLon = 8, minLat = -42, maxLat = 48;
    const px = (lon) => ((lon - minLon) / (maxLon - minLon)) * W;
    const py = (lat) => ((maxLat - lat) / (maxLat - minLat)) * H;
    const poly = (coords) => coords.map(([la, lo]) => `${px(lo).toFixed(1)},${py(la).toFixed(1)}`).join(" ");

    // Siluetas vectoriales detalladas de Norteamérica/México, Sudamérica y España.
    const tierras = [
      [[48,-125],[49,-95],[47,-67],[42,-70],[35,-75],[25,-80],[29,-84],[29,-95],[26,-97.2],[22,-97.7],[19,-96],[18,-93],[21.3,-90.3],[21.5,-87],[18,-88],[16,-88.5],[14,-83.5],[10,-83],[8,-78],[9,-80],[13.5,-88],[15,-93],[16,-95],[19,-104],[23,-106.5],[28,-111],[31.5,-114.5],[28,-112.5],[23,-109.8],[25,-112],[32.5,-117],[40,-124]],
      [[11,-75],[10,-62],[5,-52],[-5,-35],[-23,-43],[-35,-57],[-52,-69],[-42,-74],[-18,-71],[-5,-81],[5,-77]],
      [[43.7,-9.2],[43.3,-1.8],[42.4,3.2],[38.0,-0.5],[36.0,-5.6],[37.0,-9.0],[42.0,-8.9]],
    ].map((c) => `<polygon points="${poly(c)}" fill="#162233" stroke="#2c405c" stroke-width="0.9"/>`).join("");

    let rejilla = "";
    for (let lo = -120; lo <= 0; lo += 15) {
      const x = px(lo);
      rejilla += `<line x1="${x}" y1="0" x2="${x}" y2="${H}" stroke="#192638" stroke-width="0.7" stroke-dasharray="3 4"/>`;
    }
    for (let la = -40; la <= 40; la += 15) {
      const y = py(la);
      rejilla += `<line x1="0" y1="${y}" x2="${W}" y2="${y}" stroke="#192638" stroke-width="0.7" stroke-dasharray="3 4"/>`;
    }

    const max = Math.max(1, ...datos.puntos.map((p) => p.activos));
    const burbujas = datos.puntos.map((p) => {
      const x = px(p.lon), y = py(p.lat);
      const rBase = 3.2 + Math.sqrt(p.activos / max) * 7.5;
      return `<g class="mapa-nodo" data-x="${x.toFixed(1)}" data-y="${y.toFixed(1)}" data-r="${rBase.toFixed(2)}">
        <title>${esc(p.ciudad)}, ${esc(p.pais)}: ${fmt(p.activos)} usuarios activos</title>
        <circle class="halo" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(rBase + 2.5).toFixed(1)}" fill="rgba(34,211,238,0.18)"/>
        <circle class="punto" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${rBase.toFixed(1)}" fill="#22d3ee" fill-opacity="0.86" stroke="#0b1017" stroke-width="0.9"/>
        <text class="mapa-et" x="${(x + rBase + 3).toFixed(1)}" y="${(y + 3).toFixed(1)}" fill="#e2e8f0" font-size="9.5" font-weight="600">${esc(p.ciudad)} (${fmt(p.activos)})</text>
      </g>`;
    }).join("");

    const lista = datos.puntos.map((p) =>
      `<li class="mapa-item" data-lat="${p.lat}" data-lon="${p.lon}" title="Clic para centrar en ${esc(p.ciudad)}">
         <span>${esc(p.ciudad)}<small>${esc(p.pais)}</small></span><b>${fmt(p.activos)}</b>
       </li>`
    ).join("");

    // Inicializa controles de zoom y paneo en el siguiente frame tras insertarse en el DOM.
    requestAnimationFrame(() => {
      const box = document.querySelector(".mapa-svg-box");
      if (!box || box.dataset.listo) return;
      box.dataset.listo = "1";
      const svg = box.querySelector("svg");
      const nodos = Array.from(svg.querySelectorAll(".mapa-nodo"));
      let vb = { x: 0, y: 0, w: W, h: H };

      const aplicar = () => {
        vb.w = Math.max(55, Math.min(W, vb.w));
        vb.h = vb.w * (H / W);
        vb.x = Math.max(-20, Math.min(W - vb.w + 20, vb.x));
        vb.y = Math.max(-20, Math.min(H - vb.h + 20, vb.y));
        svg.setAttribute("viewBox", `${vb.x.toFixed(1)} ${vb.y.toFixed(1)} ${vb.w.toFixed(1)} ${vb.h.toFixed(1)}`);

        const zoom = W / vb.w;
        const factor = 1 / Math.pow(zoom, 0.78);
        nodos.forEach((g, idx) => {
          const cx = Number(g.dataset.x), cy = Number(g.dataset.y), r = Number(g.dataset.r) * factor;
          g.querySelector(".punto").setAttribute("r", r.toFixed(2));
          g.querySelector(".punto").setAttribute("stroke-width", (0.9 * factor).toFixed(2));
          g.querySelector(".halo").setAttribute("r", (r + 2.5 * factor).toFixed(2));
          const txt = g.querySelector(".mapa-et");
          txt.setAttribute("x", (cx + r + 3 * factor).toFixed(1));
          txt.setAttribute("y", (cy + 3 * factor).toFixed(1));
          txt.setAttribute("font-size", (9.5 * factor).toFixed(2));
          txt.style.display = (zoom >= 2.2 || idx < 3) ? "block" : "none";
        });
      };

      const hacerZoom = (factorZoom, cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2) => {
        const nw = Math.max(55, Math.min(W, vb.w * factorZoom));
        const nh = nw * (H / W);
        vb.x = cx - ((cx - vb.x) / vb.w) * nw;
        vb.y = cy - ((cy - vb.y) / vb.h) * nh;
        vb.w = nw;
        vb.h = nh;
        aplicar();
      };

      const enfocar = (lonMin, lonMax, latMin, latMax) => {
        const x1 = px(lonMin), x2 = px(lonMax), y1 = py(latMax), y2 = py(latMin);
        const w = Math.max(x2 - x1, (y2 - y1) * (W / H));
        vb = { x: (x1 + x2) / 2 - w / 2, y: (y1 + y2) / 2 - (w * H / W) / 2, w, h: w * H / W };
        aplicar();
      };

      box.querySelector("[data-act='mas']").addEventListener("click", () => hacerZoom(0.68));
      box.querySelector("[data-act='menos']").addEventListener("click", () => hacerZoom(1.45));
      box.querySelector("[data-act='mx']").addEventListener("click", () => enfocar(-118, -86, 14, 33));
      box.querySelector("[data-act='todo']").addEventListener("click", () => { vb = { x: 0, y: 0, w: W, h: H }; aplicar(); });

      svg.addEventListener("wheel", (e) => {
        e.preventDefault();
        const rect = svg.getBoundingClientRect();
        const rx = (e.clientX - rect.left) / rect.width;
        const ry = (e.clientY - rect.top) / rect.height;
        hacerZoom(e.deltaY < 0 ? 0.8 : 1.25, vb.x + rx * vb.w, vb.y + ry * vb.h);
      }, { passive: false });

      let drag = null;
      svg.addEventListener("pointerdown", (e) => {
        drag = { sx: e.clientX, sy: e.clientY, vx: vb.x, vy: vb.y };
        svg.classList.add("arrastrando");
        svg.setPointerCapture(e.pointerId);
      });
      svg.addEventListener("pointermove", (e) => {
        if (!drag) return;
        const rect = svg.getBoundingClientRect();
        vb.x = drag.vx - ((e.clientX - drag.sx) / rect.width) * vb.w;
        vb.y = drag.vy - ((e.clientY - drag.sy) / rect.height) * vb.h;
        aplicar();
      });
      const finDrag = () => { drag = null; svg.classList.remove("arrastrando"); };
      svg.addEventListener("pointerup", finDrag);
      svg.addEventListener("pointercancel", finDrag);

      box.parentElement.querySelectorAll(".mapa-item").forEach((li) => {
        li.addEventListener("click", () => {
          const la = Number(li.dataset.lat), lo = Number(li.dataset.lon);
          enfocar(lo - 5, lo + 5, la - 3.5, la + 3.5);
        });
      });

      // Abre enfocado en México por defecto para que las ciudades no se vean achocadas.
      enfocar(-118, -86, 14, 33);
    });

    return `
      <div class="mapa-layout">
        <div class="mapa-svg-box">
          <div class="mapa-controles">
            <button type="button" class="mapa-btn" data-act="mas" title="Acercar">+</button>
            <button type="button" class="mapa-btn" data-act="menos" title="Alejar">−</button>
            <button type="button" class="mapa-btn" data-act="mx">México</button>
            <button type="button" class="mapa-btn" data-act="todo">Vista completa</button>
          </div>
          <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Mapa de usuarios activos con consentimiento">${rejilla}${tierras}${burbujas}</svg>
        </div>
        <ul class="mapa-lista">${lista}</ul>
      </div>
      <p class="mapa-nota">Usa la rueda del ratón o los botones (+/-) para hacer zoom, arrastra para moverte o haz clic en una ciudad de la lista. Se muestran <b>${fmt(datos.con_consentimiento)}</b> de ${fmt(datos.total_activos)} activos en ${fmt(datos.puntos.length)} ciudades (${fmt(datos.sin_consentimiento)} sin consentimiento excluidos).</p>
    `;
  }

  return {
    barras, barrasVerticales, serieDiaria, dona, apiladas, calor, mapaActivos,
    esc, fmt, bonito, PALETA, COLOR_CANAL, COLOR_SENTIMIENTO, COLOR_ESTATUS, COLOR_TIPO,
  };
})();
