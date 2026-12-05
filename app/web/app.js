"use strict";
/* Fútbol CV — interfaz (funciona igual en el PC y en el teléfono) */

const $ = (s, el = document) => el.querySelector(s);
const enc = encodeURIComponent;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ICO = {
  subir: '<svg viewBox="0 0 24 24"><path d="M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3"/></svg>',
  atras: '<svg viewBox="0 0 24 24"><path d="M15 18l-6-6 6-6"/></svg>',
  basura: '<svg viewBox="0 0 24 24"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg>',
  check: '<svg viewBox="0 0 24 24"><path d="M5 12l5 5 9-10"/></svg>',
  video: '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9l5 3-5 3z"/></svg>',
  grafico: '<svg viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
  descargar: '<svg viewBox="0 0 24 24"><path d="M12 4v12M7 11l5 5 5-5M4 20h16"/></svg>',
  mira: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/></svg>',
};

let INFO = {};
let limpiarVista = null;
let alCerrarHoja = null;

/* ---------------------------------------------------------------- utilidades */
async function api(ruta, opciones = {}) {
  const o = { method: opciones.method || "GET", headers: {} };
  if (opciones.json !== undefined) {
    o.headers["Content-Type"] = "application/json";
    o.body = JSON.stringify(opciones.json);
  }
  const r = await fetch(ruta, o);
  if (!r.ok) {
    let detalle = `Error ${r.status}`;
    try { const d = (await r.json()).detail; if (typeof d === "string") detalle = d; } catch (_) { /* sin cuerpo */ }
    throw new Error(detalle);
  }
  return (r.headers.get("content-type") || "").includes("json") ? r.json() : r;
}

function aviso(texto, error = false) {
  const el = document.createElement("div");
  el.className = "aviso" + (error ? " error" : "");
  el.textContent = texto;
  $("#avisos").appendChild(el);
  setTimeout(() => el.remove(), error ? 6000 : 3500);
}

function hoja(html, alCerrar = null) {
  $("#hojaContenido").innerHTML = html;
  $("#hoja").hidden = false;
  alCerrarHoja = alCerrar;
  return $("#hojaContenido");
}
function cerrarHoja(cancelado = true) {
  $("#hoja").hidden = true;
  const f = alCerrarHoja;
  alCerrarHoja = null;
  if (f && cancelado) f();
}
$("#hoja").addEventListener("click", (e) => { if (e.target.dataset.cerrar !== undefined) cerrarHoja(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#hoja").hidden) cerrarHoja(); });

const fmtDur = (s) => { s = Math.round(s || 0); const m = Math.floor(s / 60); return `${m}:${String(s % 60).padStart(2, "0")}`; };
const fmtFecha = (ts) => new Date(ts * 1000).toLocaleString("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const fmtNum = (n, dec = 0) => (n == null || isNaN(n) ? "–" : Number(n).toLocaleString("es", { maximumFractionDigits: dec, minimumFractionDigits: dec }));
function textoSobre(hex) {
  const h = (hex || "#888888").replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.substr(i, 2), 16));
  return 0.299 * r + 0.587 * g + 0.114 * b > 140 ? "#000" : "#fff";
}
function encabezado(titulo, sub = "", volver = null, derecha = "") {
  return `<div class="encabezado">
    ${volver ? `<a class="volver" href="${volver}" aria-label="Volver">${ICO.atras}</a>` : ""}
    <div><h1>${esc(titulo)}</h1>${sub ? `<div class="suave chico">${sub}</div>` : ""}</div>
    ${derecha ? `<div class="derecha">${derecha}</div>` : ""}</div>`;
}
const vacio = (icono, texto) => `<div class="vacio">${icono}<div>${texto}</div></div>`;

/* ---------------------------------------------------------------- navegación */
const RUTAS = { videos: vistaVideos, calibrar: vistaCalibrar, analisis: vistaAnalisis, resultado: vistaResultado, reporte: vistaReporte };

async function navegar() {
  if (limpiarVista) { limpiarVista(); limpiarVista = null; }
  if (!$("#hoja").hidden) cerrarHoja(false);
  const [nombre, ...resto] = (location.hash.replace(/^#\/?/, "") || "videos").split("/");
  const pestaña = ["videos", "calibrar"].includes(nombre) || !RUTAS[nombre] ? "videos" : "analisis";
  document.querySelectorAll("[data-tab]").forEach((a) => a.classList.toggle("activo", a.dataset.tab === pestaña));
  const v = $("#vista");
  v.innerHTML = '<div class="cargando"><div class="ruedita"></div></div>';
  window.scrollTo(0, 0);
  try {
    await (RUTAS[nombre] || vistaVideos)(v, ...resto.map(decodeURIComponent));
  } catch (e) {
    v.innerHTML = encabezado("Algo salió mal", "", "#/videos") + `<div class="tarjeta">${esc(e.message)}</div>`;
  }
}
window.addEventListener("hashchange", navegar);

/* ================================================================== VIDEOS */
async function vistaVideos(v) {
  v.innerHTML = encabezado("Videos", "Sube un partido, calibra la cancha y analízalo") + `
    <label class="subida" id="zona">
      ${ICO.subir}<b>Subir video</b>
      <span class="suave chico">Toca para elegirlo o arrástralo aquí · MP4, MOV, MKV…</span>
      <input type="file" accept="video/*,.mkv,.avi" id="archivo">
      <div class="barra-prog" id="prog" hidden><div></div></div>
      <span class="chico suave" id="estadoSubida"></span>
    </label>
    <div class="lista" id="lista"></div>`;

  const zona = $("#zona");
  $("#archivo").addEventListener("change", (e) => e.target.files[0] && subir(e.target.files[0]));
  zona.addEventListener("dragover", (e) => { e.preventDefault(); zona.classList.add("encima"); });
  zona.addEventListener("dragleave", () => zona.classList.remove("encima"));
  zona.addEventListener("drop", (e) => {
    e.preventDefault(); zona.classList.remove("encima");
    if (e.dataTransfer.files[0]) subir(e.dataTransfer.files[0]);
  });

  const lista = $("#lista");
  let videos = [];
  async function cargar() {
    videos = await api("/api/videos");
    lista.innerHTML = videos.length ? videos.map(tarjetaVideo).join("")
      : vacio(ICO.video, "Todavía no hay videos. Sube uno para empezar.");
  }
  lista.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-acc]");
    if (!b) return;
    const vd = videos.find((x) => x.id === b.dataset.id);
    if (b.dataset.acc === "analizar") hojaAnalizar(vd);
    if (b.dataset.acc === "borrar" && confirm(`¿Eliminar "${vd.id}"? Los análisis ya hechos se conservan.`)) {
      try { await api(`/api/videos/${enc(vd.id)}`, { method: "DELETE" }); aviso("Video eliminado"); cargar(); }
      catch (err) { aviso(err.message, true); }
    }
  });

  function subir(archivo) {
    const prog = $("#prog"), estado = $("#estadoSubida");
    prog.hidden = false;
    const fd = new FormData();
    fd.append("archivo", archivo);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/videos");
    xhr.upload.onprogress = (e) => {
      if (!e.lengthComputable) return;
      const p = (e.loaded / e.total) * 100;
      prog.firstElementChild.style.width = p + "%";
      estado.textContent = `Subiendo… ${p.toFixed(0)}% de ${(e.total / 1e6).toFixed(0)} MB`;
    };
    xhr.onload = () => {
      prog.hidden = true; estado.textContent = ""; $("#archivo").value = "";
      if (xhr.status === 200) { aviso("Video subido"); cargar(); }
      else { let m = "No se pudo subir"; try { m = JSON.parse(xhr.responseText).detail; } catch (_) {} aviso(m, true); }
    };
    xhr.onerror = () => { prog.hidden = true; estado.textContent = ""; aviso("Se perdió la conexión durante la subida", true); };
    xhr.send(fd);
  }
  await cargar();
}

function tarjetaVideo(vd) {
  const t = Math.min(3, vd.duracion / 2);
  return `<div class="tarjeta video-item">
    <img loading="lazy" src="/api/videos/${enc(vd.id)}/frame?t=${t}&ancho=320" alt="">
    <div>
      <div class="titulo-item">${esc(vd.id)}</div>
      <div class="meta-linea">
        <span class="etiqueta">${fmtDur(vd.duracion)}</span>
        <span class="etiqueta">${vd.ancho}×${vd.alto}</span>
        <span class="etiqueta">${fmtNum(vd.tamano_mb)} MB</span>
        ${vd.calibrado ? '<span class="etiqueta ok">✓ Calibrado</span>' : '<span class="etiqueta alerta">Sin calibrar</span>'}
      </div>
      <div class="acciones">
        <button class="btn chico" data-acc="analizar" data-id="${esc(vd.id)}">${ICO.grafico} Analizar</button>
        <a class="btn chico sec" href="#/calibrar/${enc(vd.id)}">${ICO.mira} ${vd.calibrado ? "Recalibrar" : "Calibrar"}</a>
        <button class="btn chico peligro" data-acc="borrar" data-id="${esc(vd.id)}" aria-label="Eliminar">${ICO.basura}</button>
      </div>
    </div></div>`;
}

function hojaAnalizar(vd) {
  const c = hoja(`
    <h2>Analizar video</h2>
    <p class="suave chico">${esc(vd.id)} · ${fmtDur(vd.duracion)}</p>
    ${vd.calibrado ? "" : `<div class="nota">Este video no está calibrado: verás a los jugadores y sus equipos, pero no distancias ni velocidades.
      <a href="#/calibrar/${enc(vd.id)}">Calibrar primero</a></div>`}
    <h3>Calidad</h3>
    <div class="opciones">
      <label class="opcion"><input type="radio" name="cal" value="rapida"><div><b>Rápida</b><span>Modelo pequeño, 1 de cada 2 frames. Ideal para probar.</span></div></label>
      <label class="opcion"><input type="radio" name="cal" value="normal" checked><div><b>Normal</b><span>Buen equilibrio entre precisión y tiempo. Recomendada.</span></div></label>
      <label class="opcion"><input type="radio" name="cal" value="maxima"><div><b>Máxima</b><span>Modelo grande y más resolución. Lenta si el PC no tiene GPU.</span></div></label>
    </div>
    <h3>Tramo del video</h3>
    <div class="dos" style="margin-top:.5rem">
      <label class="campo">Desde (segundos)<input type="number" id="ini" min="0" value="0" inputmode="numeric"></label>
      <label class="campo">Duración (segundos)<input type="number" id="dur" min="1" placeholder="Todo" inputmode="numeric"></label>
    </div>
    <button class="btn ancho" id="comenzar">Comenzar análisis</button>`);
  $("#comenzar", c).addEventListener("click", async (e) => {
    e.target.disabled = true;
    try {
      await api("/api/analisis", { method: "POST", json: {
        video: vd.id, calidad: $("input[name=cal]:checked", c).value,
        inicio: Number($("#ini", c).value) || 0, duracion: Number($("#dur", c).value) || null } });
      cerrarHoja(false);
      aviso("Análisis en marcha");
      location.hash = "#/analisis";
    } catch (err) { aviso(err.message, true); e.target.disabled = false; }
  });
}

/* ============================================================== CALIBRACIÓN */
async function vistaCalibrar(v, vid) {
  const vd = (await api("/api/videos")).find((x) => x.id === vid);
  if (!vd) throw new Error("Video no encontrado");
  let previa = null;
  try { previa = await api(`/api/videos/${enc(vid)}/calibracion`); } catch (_) { /* sin calibrar */ }

  const st = {
    largo: previa?.largo ?? 105, ancho: previa?.ancho ?? 68,
    segundo: previa?.segundo ?? Math.min(5, vd.duracion / 2),
    puntos: previa?.puntos ?? [], zoom: 1, pend: null,
  };
  let refs = [], lineas = [];
  async function cargarCancha() {
    [refs, lineas] = await Promise.all([
      api(`/api/cancha/referencias?largo=${st.largo}&ancho=${st.ancho}`),
      api(`/api/cancha/lineas?largo=${st.largo}&ancho=${st.ancho}`)]);
  }
  await cargarCancha();

  v.innerHTML = encabezado("Calibrar cancha", esc(vid), "#/videos") + `
    <div class="cal-grid">
      <div>
        <div class="lienzo" id="lienzo"><div class="capa" id="capa"><img id="img" alt="Frame del video"></div></div>
        <div class="herr">
          <span class="chico suave">Momento</span>
          <input type="range" id="seg" min="0" max="${Math.max(0, vd.duracion - 0.5)}" step="0.5" value="${st.segundo}">
          <span class="chico" id="segTxt" style="min-width:3.2em">${fmtDur(st.segundo)}</span>
          <button class="btn chico sec" id="zMenos" aria-label="Alejar">−</button>
          <button class="btn chico sec" id="zMas" aria-label="Acercar">+</button>
        </div>
      </div>
      <div class="tarjeta">
        <div class="paso"><b>1.</b><span>Elige un momento donde se vean bien las líneas.</span></div>
        <div class="paso"><b>2.</b><span>Toca en la imagen un punto que reconozcas (esquina, área, centro…). Usa + para acercar.</span></div>
        <div class="paso"><b>3.</b><span>Marca en el mapa a qué punto corresponde.</span></div>
        <div class="paso"><b>4.</b><span>Repite con 4 a 8 puntos repartidos, sin que queden todos en línea.</span></div>
        <ul class="puntos" id="puntos"></ul>
        <div class="dos">
          <label class="campo">Largo cancha (m)<input type="number" id="largo" value="${st.largo}" step="0.5"></label>
          <label class="campo">Ancho cancha (m)<input type="number" id="ancho" value="${st.ancho}" step="0.5"></label>
        </div>
        <button class="btn ancho" id="guardar">Guardar calibración</button>
        <div id="verif" style="margin-top:1rem"></div>
      </div>
    </div>`;

  const img = $("#img"), capa = $("#capa");
  const cargarFrame = () => { img.src = `/api/videos/${enc(vid)}/frame?t=${st.segundo}`; };
  img.addEventListener("load", dibujar);
  cargarFrame();

  let tSeg;
  $("#seg").addEventListener("input", (e) => {
    st.segundo = Number(e.target.value);
    $("#segTxt").textContent = fmtDur(st.segundo);
    clearTimeout(tSeg); tSeg = setTimeout(cargarFrame, 250);
  });
  const fijarZoom = (z) => { st.zoom = Math.min(4, Math.max(1, z)); capa.style.width = st.zoom * 100 + "%"; };
  $("#zMas").addEventListener("click", () => fijarZoom(st.zoom + 0.5));
  $("#zMenos").addEventListener("click", () => fijarZoom(st.zoom - 0.5));
  for (const id of ["largo", "ancho"]) {
    $("#" + id).addEventListener("change", async (e) => {
      st[id] = Number(e.target.value) || (id === "largo" ? 105 : 68);
      await cargarCancha();
      aviso("Medidas actualizadas. Si ya marcaste puntos con nombre, vuelve a marcarlos.");
    });
  }

  img.addEventListener("click", (e) => {
    const r = img.getBoundingClientRect();
    st.pend = { x: ((e.clientX - r.left) / r.width) * img.naturalWidth, y: ((e.clientY - r.top) / r.height) * img.naturalHeight };
    dibujar();
    elegirReferencia();
  });

  function dibujar() {
    capa.querySelectorAll(".marca-p").forEach((m) => m.remove());
    if (!img.naturalWidth) return;
    const poner = (p, texto, clase = "") => {
      const m = document.createElement("div");
      m.className = "marca-p " + clase;
      m.style.left = (p.x / img.naturalWidth) * 100 + "%";
      m.style.top = (p.y / img.naturalHeight) * 100 + "%";
      m.textContent = texto;
      capa.appendChild(m);
    };
    st.puntos.forEach((p, i) => poner({ x: p.imagen[0], y: p.imagen[1] }, i + 1));
    if (st.pend) poner(st.pend, "?", "pend");
    $("#puntos").innerHTML = st.puntos.length
      ? st.puntos.map((p, i) => `<li><span class="n">${i + 1}</span><span>${esc(p.nombre)}<br>
          <span class="suave">(${p.cancha[0].toFixed(1)}, ${p.cancha[1].toFixed(1)}) m</span></span>
          <button data-quitar="${i}" aria-label="Quitar">✕</button></li>`).join("")
      : '<li class="suave">Aún no hay puntos.</li>';
    $("#guardar").disabled = st.puntos.length < 4;
    $("#guardar").textContent = st.puntos.length < 4 ? `Faltan ${4 - st.puntos.length} puntos` : "Guardar calibración";
  }
  $("#puntos").addEventListener("click", (e) => {
    const b = e.target.closest("[data-quitar]");
    if (b) { st.puntos.splice(Number(b.dataset.quitar), 1); dibujar(); }
  });

  function elegirReferencia() {
    let elegido = null;
    const usados = new Set(st.puntos.map((p) => p.nombre));
    const c = hoja(`
      <h2>¿Qué punto de la cancha es?</h2>
      <p class="suave chico">Toca en el mapa el punto que marcaste en la imagen.</p>
      ${svgCancha(lineas, st.largo, st.ancho, refs, usados)}
      <p id="refNombre" class="chico" style="min-height:1.4em;margin:.6rem 0">&nbsp;</p>
      <details style="margin-bottom:1rem"><summary class="chico suave">Otro punto (coordenadas en metros)</summary>
        <div class="dos" style="margin-top:.6rem">
          <label class="campo">X (0–${st.largo})<input type="number" id="mx" step="0.1" inputmode="decimal"></label>
          <label class="campo">Y (0–${st.ancho})<input type="number" id="my" step="0.1" inputmode="decimal"></label>
        </div></details>
      <div class="dos"><button class="btn sec" id="cancelar">Cancelar</button><button class="btn" id="agregar" disabled>Agregar punto</button></div>`,
      () => { st.pend = null; dibujar(); });

    c.querySelectorAll("[data-ref]").forEach((el) => el.addEventListener("click", () => {
      const r = refs[Number(el.dataset.ref)];
      elegido = { nombre: r.nombre, cancha: [r.x, r.y] };
      c.querySelectorAll(".ref").forEach((x) => x.classList.toggle("sel", x.dataset.i === el.dataset.ref));
      $("#refNombre", c).innerHTML = `<b>${esc(r.nombre)}</b> <span class="suave">(${r.x.toFixed(1)}, ${r.y.toFixed(1)})</span>`;
      $("#agregar", c).disabled = false;
    }));
    const manual = () => {
      const x = parseFloat($("#mx", c).value), y = parseFloat($("#my", c).value);
      if (!isNaN(x) && !isNaN(y)) {
        elegido = { nombre: `Punto (${x}, ${y})`, cancha: [x, y] };
        c.querySelectorAll(".ref").forEach((r) => r.classList.remove("sel"));
        $("#refNombre", c).innerHTML = `<b>Punto manual</b> <span class="suave">(${x}, ${y})</span>`;
        $("#agregar", c).disabled = false;
      }
    };
    $("#mx", c).addEventListener("input", manual);
    $("#my", c).addEventListener("input", manual);
    $("#cancelar", c).addEventListener("click", () => cerrarHoja());
    $("#agregar", c).addEventListener("click", () => {
      st.puntos = st.puntos.filter((p) => p.nombre !== elegido.nombre);
      st.puntos.push({ nombre: elegido.nombre, imagen: [st.pend.x, st.pend.y], cancha: elegido.cancha });
      st.pend = null;
      cerrarHoja(false);
      dibujar();
    });
  }

  function mostrarVerificacion(error) {
    const clase = error < 1 ? "ok" : error < 2.5 ? "alerta" : "mal";
    const texto = error < 1 ? "Muy buena" : error < 2.5 ? "Aceptable" : "Revisa los puntos";
    $("#verif").innerHTML = `<div class="meta-linea" style="margin-bottom:.5rem">
        <span class="etiqueta ${clase}">${texto}: error ${fmtNum(error, 2)} m</span></div>
      <img src="/api/videos/${enc(vid)}/calibracion/verificacion.jpg?v=${Date.now()}" style="width:100%;border-radius:10px" alt="Verificación">
      <p class="chico suave">Las líneas amarillas deben calzar con las de la cancha.</p>`;
  }

  $("#guardar").addEventListener("click", async (e) => {
    e.target.disabled = true;
    try {
      const r = await api(`/api/videos/${enc(vid)}/calibracion`, { method: "POST", json: {
        largo: st.largo, ancho: st.ancho, segundo: st.segundo, puntos: st.puntos } });
      aviso("Calibración guardada");
      mostrarVerificacion(r.error_m);
    } catch (err) { aviso(err.message, true); }
    e.target.disabled = false;
  });

  if (previa) mostrarVerificacion(previa.error_m);
  dibujar();
}

function svgCancha(lineas, largo, ancho, refs, usados) {
  const lin = lineas.map((l) => `<polyline class="lin" points="${l.map((p) => p.join(",")).join(" ")}"/>`).join("");
  const pts = refs.map((r, i) => `
    <circle class="zona" cx="${r.x}" cy="${r.y}" r="3.6" data-ref="${i}"/>
    <circle class="ref ${usados.has(r.nombre) ? "usado" : ""}" cx="${r.x}" cy="${r.y}" r="1.5" data-ref="${i}" data-i="${i}"><title>${esc(r.nombre)}</title></circle>`).join("");
  return `<svg class="mini-cancha" viewBox="-4 -4 ${largo + 8} ${ancho + 8}">${lin}${pts}</svg>`;
}

/* ================================================================ ANÁLISIS */
const ESTADOS = {
  en_cola: ["En cola", "alerta"], procesando: ["Procesando", "ok"], terminado: ["Listo", "ok"],
  error: ["Error", "mal"], cancelado: ["Cancelado", ""], interrumpido: ["Interrumpido", "alerta"],
};
const CALIDAD_TXT = { rapida: "Rápida", normal: "Normal", maxima: "Máxima" };

async function vistaAnalisis(v) {
  v.innerHTML = encabezado("Análisis", "Puedes cerrar esta pantalla: el análisis sigue en el PC") + '<div class="lista" id="lista"></div>';
  const lista = $("#lista");
  async function pintar() {
    const ts = await api("/api/analisis");
    lista.innerHTML = ts.length ? ts.map(tarjetaTrabajo).join("")
      : vacio(ICO.grafico, 'Aún no hay análisis. Ve a <a href="#/videos">Videos</a> y presiona Analizar.');
  }
  lista.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-acc]");
    if (!b) return;
    try {
      if (b.dataset.acc === "cancelar") { await api(`/api/analisis/${enc(b.dataset.id)}/cancelar`, { method: "POST" }); aviso("Cancelando…"); }
      if (b.dataset.acc === "borrar" && confirm("¿Borrar este análisis y sus resultados?")) {
        await api(`/api/analisis/${enc(b.dataset.id)}`, { method: "DELETE" }); aviso("Análisis borrado");
      }
      pintar();
    } catch (err) { aviso(err.message, true); }
  });
  await pintar();
  const t = setInterval(() => pintar().catch(() => {}), 2000);
  limpiarVista = () => clearInterval(t);
}

function tarjetaTrabajo(e) {
  const [txt, clase] = ESTADOS[e.estado] || [e.estado, ""];
  const activo = e.estado === "procesando" || e.estado === "en_cola";
  const pct = Math.round((e.progreso || 0) * 100);
  const op = e.opciones || {};
  const tramo = op.duracion ? `${fmtDur(op.inicio)}–${fmtDur(op.inicio + op.duracion)}` : op.inicio ? `desde ${fmtDur(op.inicio)}` : "completo";
  return `<div class="tarjeta trabajo"><div class="fila">
      <div><div class="titulo-item">${esc(e.video)}</div>
        <div class="meta-linea">
          <span class="etiqueta ${clase}">${txt}${e.estado === "procesando" ? ` ${pct}%` : ""}</span>
          <span class="etiqueta">${fmtFecha(e.creado)}</span>
          <span class="etiqueta">${CALIDAD_TXT[e.calidad] || "–"}</span>
          <span class="etiqueta">Tramo ${tramo}</span>
          ${e.calibrado ? "" : '<span class="etiqueta alerta">Sin calibrar</span>'}
        </div></div>
      <div class="der">
        ${e.estado === "terminado" ? `<a class="btn chico" href="#/resultado/${enc(e.id)}">Ver resultados</a>` : ""}
        ${activo ? `<button class="btn chico sec" data-acc="cancelar" data-id="${esc(e.id)}">Cancelar</button>`
                 : `<button class="btn chico peligro" data-acc="borrar" data-id="${esc(e.id)}" aria-label="Borrar">${ICO.basura}</button>`}
      </div></div>
    ${activo ? `<div class="barra-prog"><div style="width:${pct}%"></div></div>` : ""}
    ${e.estado !== "terminado" ? `<div class="msg">${esc(e.mensaje || "")}</div>` : ""}
  </div>`;
}

/* =============================================================== RESULTADOS */
async function vistaResultado(v, aid) {
  const e = await api(`/api/analisis/${enc(aid)}`);
  if (e.estado !== "terminado") {
    v.innerHTML = encabezado("Resultados", esc(e.video), "#/analisis") + '<div class="tarjeta">Este análisis todavía no termina.</div>';
    return;
  }
  const d = await api(`/api/analisis/${enc(aid)}/jugadores`);
  const st = { filtro: "todos", orden: d.calibrado ? "distancia_m" : "tiempo_seguido_s", sel: new Set() };
  const equipos = [...new Set(d.jugadores.map((j) => j.equipo))].sort();
  const colorDe = (eq) => d.colores[eq] || (eq === "otro" ? "#ffd700" : "#999999");
  const nombreEq = (eq) => (eq === "otro" ? "Otros" : eq === "?" ? "Sin equipo" : `Equipo ${eq}`);

  v.innerHTML = encabezado("Resultados", `${esc(e.video)} · ${fmtFecha(e.creado)}`, "#/analisis",
    `<a class="btn chico sec" href="/api/analisis/${enc(aid)}/posiciones.csv" download>${ICO.descargar} CSV</a>`) + `
    ${d.calibrado ? "" : '<div class="nota">Este análisis no estaba calibrado, así que solo hay tiempos (sin distancias ni velocidades).</div>'}
    <div class="res-grid">
      <div>
        <video controls playsinline preload="metadata" src="/api/analisis/${enc(aid)}/video"></video>
        <p class="chico suave">Busca en el video el número del jugador que te interesa y selecciónalo en la lista.
          Si el mismo jugador aparece con varios números, selecciónalos todos.</p>
      </div>
      <div>
        <div class="filtros" id="filtros">
          <button class="chip on" data-f="todos">Todos</button>
          ${equipos.map((eq) => `<button class="chip" data-f="${esc(eq)}"><span class="punto-color" style="background:${colorDe(eq)}"></span>${nombreEq(eq)}</button>`).join("")}
          <select id="orden" aria-label="Ordenar" style="margin-left:auto">
            ${d.calibrado ? '<option value="distancia_m">Más distancia</option><option value="vel_max_kmh">Más velocidad</option><option value="sprints">Más sprints</option>' : ""}
            <option value="tiempo_seguido_s">Más tiempo en video</option><option value="id">Número</option>
          </select>
        </div>
        <div class="jugadores" id="jug"></div>
      </div>
    </div>
    <div class="accion-flotante" id="accion" hidden>
      <span class="chico" id="selTxt" style="white-space:nowrap"></span>
      <input type="text" id="nombre" placeholder="Nombre (opcional)" maxlength="40">
      <button class="btn" id="verRep">Ver reporte</button>
    </div>`;

  function pintar() {
    let js = d.jugadores.filter((j) => st.filtro === "todos" || j.equipo === st.filtro);
    js = js.sort((a, b) => (st.orden === "id" ? a.id - b.id : (b[st.orden] ?? 0) - (a[st.orden] ?? 0)));
    $("#jug").innerHTML = js.length ? js.map((j) => {
      const c = colorDe(j.equipo);
      const datos = d.calibrado
        ? `<div><b>${fmtNum(j.distancia_m)}</b><span>metros</span></div><div><b>${fmtNum(j.vel_max_kmh, 1)}</b><span>km/h máx</span></div>
           <div><b>${fmtNum(j.sprints)}</b><span>sprints</span></div><div><b>${fmtDur(j.tiempo_seguido_s)}</b><span>en video</span></div>`
        : `<div><b>${fmtDur(j.tiempo_seguido_s)}</b><span>en video</span></div><div><b>${esc(nombreEq(j.equipo))}</b><span>equipo</span></div>`;
      return `<button class="jug ${st.sel.has(j.id) ? "sel" : ""}" data-id="${j.id}">
        <div class="foto">${j.miniatura ? `<img loading="lazy" src="/api/analisis/${enc(aid)}/miniaturas/${j.id}.jpg" alt="">` : ""}</div>
        <span class="num" style="background:${c};color:${textoSobre(c)}">#${j.id}</span>
        <span class="check">${ICO.check}</span>
        <div class="datos">${datos}</div></button>`;
    }).join("") : vacio("", "No hay jugadores con este filtro.");
    $("#accion").hidden = st.sel.size === 0 || !d.calibrado;
    $("#selTxt").textContent = st.sel.size === 1 ? `#${[...st.sel][0]}` : `${st.sel.size} números`;
  }
  $("#jug").addEventListener("click", (ev) => {
    const b = ev.target.closest(".jug");
    if (!b) return;
    const id = Number(b.dataset.id);
    st.sel.has(id) ? st.sel.delete(id) : st.sel.add(id);
    if (!d.calibrado) aviso("Calibra el video y vuelve a analizar para ver el reporte de rendimiento.");
    pintar();
  });
  $("#filtros").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-f]");
    if (!b) return;
    st.filtro = b.dataset.f;
    document.querySelectorAll("#filtros .chip").forEach((x) => x.classList.toggle("on", x === b));
    pintar();
  });
  $("#orden").value = st.orden;
  $("#orden").addEventListener("change", (ev) => { st.orden = ev.target.value; pintar(); });
  $("#verRep").addEventListener("click", () => {
    location.hash = `#/reporte/${enc(aid)}/${[...st.sel].join(",")}/${enc($("#nombre").value.trim())}`;
  });
  pintar();
}

/* ================================================================== REPORTE */
async function vistaReporte(v, aid, ids, nombre) {
  const r = await api(`/api/analisis/${enc(aid)}/reporte`, { method: "POST",
    json: { ids: ids.split(",").map(Number), nombre: nombre || null } });
  const kpi = (val, unidad, etiqueta) => `<div class="kpi"><div class="v">${val}<small>${unidad}</small></div><div class="l">${etiqueta}</div></div>`;
  v.innerHTML = encabezado(r.jugador.replace(/^jugador_/, "Jugador #").replace(/_/g, ", #"),
      `Números ${r.ids.map((i) => "#" + i).join(", ")}${r.equipo ? ` · Equipo ${esc(r.equipo)}` : ""}`, `#/resultado/${enc(aid)}`) + `
    <div class="kpis">
      ${kpi(fmtNum(r.distancia_m), "m", "Distancia recorrida")}
      ${kpi(fmtNum(r.vel_max_kmh, 1), "km/h", "Velocidad máxima")}
      ${kpi(fmtNum(r.sprints), "", "Sprints (&gt;25,2 km/h)")}
      ${kpi(fmtNum(r.distancia_alta_intensidad_m), "m", "A alta intensidad (&gt;19,8 km/h)")}
      ${kpi(fmtNum(r.vel_media_kmh, 1), "km/h", "Velocidad media")}
      ${kpi(fmtNum(r.distancia_por_min_m), "m/min", "Distancia por minuto")}
      ${kpi(fmtDur(r.tiempo_seguido_s), "", "Tiempo seguido en video")}
      ${kpi(fmtNum(r.distancia_sprint_m), "m", "Distancia en sprint")}
    </div>
    <div class="graficos">
      <figure><img src="${r.graficos.mapa_calor}" alt="Mapa de calor"></figure>
      <figure><img src="${r.graficos.recorrido}" alt="Recorrido"></figure>
      <figure class="ancho"><img src="${r.graficos.velocidad}" alt="Velocidad en el tiempo"></figure>
    </div>`;
}

/* ================================================================= TELÉFONO */
$("#btnTelefono").addEventListener("click", () => {
  hoja(`<h2>Usar desde el teléfono</h2>
    <p class="suave chico">1. Conecta el teléfono a la <b>misma red WiFi</b> que este PC.<br>
    2. Abre la cámara y escanea el código.<br>
    3. En el navegador del teléfono usa “Agregar a pantalla de inicio” para tenerla como app.</p>
    <img class="qr" src="/api/qr.png" alt="Código QR">
    <div class="url">${esc(INFO.url_telefono)}</div>
    <p class="chico suave">Si no carga, revisa que el firewall de Windows permita Python en redes privadas.
    El PC debe quedar encendido con la app abierta mientras la usas.</p>
    <button class="btn ancho sec" data-cerrar>Cerrar</button>`);
});

async function revisarTrabajos() {
  try {
    const n = (await api("/api/analisis")).filter((e) => e.estado === "procesando" || e.estado === "en_cola").length;
    for (const id of ["badge", "badge2"]) { $("#" + id).hidden = !n; $("#" + id).textContent = n; }
  } catch (_) { /* sin conexión momentánea */ }
}

(async function iniciar() {
  if (location.search.includes("token=")) history.replaceState(null, "", "/" + location.hash);
  try {
    INFO = await api("/api/info");
  } catch (e) {
    $("#vista").innerHTML = encabezado("Sin acceso") + `<div class="tarjeta">${esc(e.message)}</div>`;
    return;
  }
  $("#btnTelefono").hidden = !INFO.local;
  navegar();
  revisarTrabajos();
  setInterval(revisarTrabajos, 4000);
})();
