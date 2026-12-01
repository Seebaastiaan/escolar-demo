"use strict";

// ---------- Estado y utilidades ----------
const estado = { token: null, yo: null, cache: {} };
const $ = (sel, raiz = document) => raiz.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const iniciales = (n) => esc(String(n || "?").replace(/^(Prof\.|Profa\.|Coord\.)\s*/, "").split(/\s+/).slice(0, 2).map((p) => p[0]).join("").toUpperCase());
const ROL = { admin: "Administración", coordinador: "Coordinación", profesor: "Docente", alumno: "Alumno" };

function leer(clave) { try { return localStorage.getItem(clave); } catch { return null; } }
function guardar(clave, valor) { try { valor == null ? localStorage.removeItem(clave) : localStorage.setItem(clave, valor); } catch { /* sin almacenamiento */ } }

async function api(ruta, { metodo = "GET", cuerpo } = {}) {
  const r = await fetch(ruta, {
    method: metodo,
    headers: { Authorization: `Bearer ${estado.token}`, ...(cuerpo ? { "Content-Type": "application/json" } : {}) },
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  if (r.status === 401) { salir(); throw new Error("Tu sesión terminó"); }
  if (r.status === 204) return null;
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) {
    const d = datos.detail;
    throw new Error(Array.isArray(d) ? d.map((e) => e.msg).join(" · ") : d || `Error ${r.status}`);
  }
  return datos;
}

function aviso(texto, tipo = "") {
  const el = document.createElement("div");
  el.className = `aviso ${tipo}`;
  el.textContent = texto;
  $("#avisos").append(el);
  setTimeout(() => el.remove(), 4200);
}

async function intentar(fn, ok) {
  try { const r = await fn(); if (ok) aviso(ok, "ok"); return r; } catch (e) { aviso(e.message, "error"); throw e; }
}

const insignia = (texto, color = "") => `<span class="insignia ${color}">${esc(texto)}</span>`;
const vacio = (icono, texto) => `<div class="vacio"><span class="grande">${icono}</span>${esc(texto)}</div>`;
const nota = (c) => (c == null ? '<span class="tenue">—</span>' : `<span class="nota ${Number(c) < 6 ? "roja" : ""}">${Number(c).toFixed(1)}</span>`);
const resultado = (r, est) => est === "baja" ? insignia("Baja", "ambar") : r === "aprobada" ? insignia("Aprobada", "verde") : r === "reprobada" ? insignia("Reprobada", "rojo") : insignia("En curso", "azul");
const puede = (...roles) => roles.includes(estado.yo?.rol);

// Catálogos que casi todas las vistas usan
async function catalogos() {
  const [materias, periodos] = await Promise.all([api("/materias"), api("/periodos")]);
  estado.cache.materias = Object.fromEntries(materias.map((m) => [m.id, m]));
  estado.cache.periodos = Object.fromEntries(periodos.map((p) => [p.id, p]));
  return { materias, periodos, actual: periodos.find((p) => p.abierto) || periodos[0] };
}

// ---------- Modal de formulario ----------
function formulario(titulo, campos, { aceptar = "Guardar" } = {}) {
  const cuerpo = campos.map((c) => {
    const id = `f-${c.nombre}`;
    const req = c.requerido ? "required" : "";
    let control;
    if (c.opciones) {
      control = `<select id="${id}" name="${c.nombre}" ${req}>${c.opciones.map(([v, t]) => `<option value="${esc(v)}" ${String(v) === String(c.valor ?? "") ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
    } else {
      control = `<input id="${id}" name="${c.nombre}" type="${c.tipo || "text"}" value="${esc(c.valor ?? "")}" placeholder="${esc(c.ayuda || "")}" ${c.paso ? `step="${c.paso}"` : ""} ${req}>`;
    }
    return `<div class="campo ${c.ancho ? "" : ""}"><label for="${id}">${esc(c.etiqueta)}</label>${control}</div>`;
  });
  $("#modal-titulo").textContent = titulo;
  $("#modal-cuerpo").innerHTML = cuerpo.join("");
  $("#modal-aceptar").textContent = aceptar;
  const modal = $("#modal");
  modal.returnValue = "";
  modal.showModal();
  return new Promise((resolver) => {
    modal.addEventListener("close", () => {
      if (modal.returnValue !== "aceptar") return resolver(null);
      const datos = {};
      for (const c of campos) {
        const v = $(`#f-${c.nombre}`).value.trim();
        datos[c.nombre] = v === "" ? null : c.tipo === "number" && c.entero ? Number(v) : v;
      }
      resolver(datos);
    }, { once: true });
  });
}

function confirmar(titulo, texto, boton = "Confirmar") {
  $("#modal-titulo").textContent = titulo;
  $("#modal-cuerpo").innerHTML = `<p>${esc(texto)}</p>`;
  $("#modal-aceptar").textContent = boton;
  const modal = $("#modal");
  modal.returnValue = "";
  modal.showModal();
  return new Promise((r) => modal.addEventListener("close", () => r(modal.returnValue === "aceptar"), { once: true }));
}

// ---------- Navegación ----------
const MENU = [
  { ruta: "inicio", texto: "Inicio", ico: "◎", roles: ["admin", "coordinador", "profesor", "alumno"] },
  { ruta: "alumnos", texto: "Alumnos", ico: "☺", roles: ["admin", "coordinador", "profesor"] },
  { ruta: "grupos", texto: "Grupos", ico: "▦", roles: ["admin", "coordinador", "profesor"] },
  { ruta: "materias", texto: "Materias", ico: "❖", roles: ["admin", "coordinador", "profesor", "alumno"] },
  { ruta: "periodos", texto: "Periodos", ico: "◷", roles: ["admin", "coordinador"] },
  { ruta: "mi-carga", texto: "Mi carga", ico: "✎", roles: ["alumno"] },
  { ruta: "mi-kardex", texto: "Mi kárdex", ico: "★", roles: ["alumno"] },
];

function pintarMenu(actual) {
  $("#menu").innerHTML = MENU.filter((m) => m.roles.includes(estado.yo.rol))
    .map((m) => `<a href="#/${m.ruta}" class="${actual === m.ruta ? "activo" : ""}"><span class="ico">${m.ico}</span>${m.texto}</a>`).join("");
}

function encabezado(titulo, miga, acciones = "") {
  $("#titulo").textContent = titulo;
  $("#miga").textContent = miga;
  $("#acciones").innerHTML = acciones;
}

async function navegar() {
  const [ruta = "inicio", param] = location.hash.replace(/^#\/?/, "").split("/");
  const vistas = { inicio, alumnos, grupos, grupo, materias, periodos, kardex, "mi-carga": miCarga, "mi-kardex": () => kardex(estado.yo.alumno_id) };
  pintarMenu(ruta === "grupo" ? "grupos" : ruta === "kardex" ? "alumnos" : ruta);
  $(".lateral").classList.remove("abierto");
  const vista = $("#vista");
  vista.innerHTML = '<div class="vacio">Cargando…</div>';
  try {
    await (vistas[ruta] || inicio)(param);
  } catch (e) {
    vista.innerHTML = vacio("⚠", e.message);
  }
  vista.style.animation = "none"; void vista.offsetWidth; vista.style.animation = "";
}

// ---------- Vistas ----------
async function inicio() {
  const nombre = estado.yo.nombre.split(" ").slice(0, 2).join(" ");
  encabezado(`Hola, ${nombre}`, new Date().toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" }));
  if (estado.yo.rol === "alumno") return inicioAlumno();
  const { actual } = await catalogos();
  const grupos = await api(`/grupos${actual ? `?periodo_id=${actual.id}` : ""}`);
  const inscritos = grupos.reduce((s, g) => s + g.inscritos, 0);
  const cupo = grupos.reduce((s, g) => s + g.cupo, 0);
  const alumnosN = puede("admin", "coordinador", "profesor") ? (await api("/alumnos")).length : 0;
  const metricas = [
    ["☺", alumnosN, "Alumnos registrados"],
    ["▦", grupos.length, `Grupos en ${actual?.clave ?? "el periodo"}`],
    ["◔", cupo ? `${Math.round((100 * inscritos) / cupo)}%` : "—", "Ocupación de los grupos"],
    ["✓", grupos.filter((g) => g.acta_cerrada).length, "Actas cerradas"],
  ];
  let html = `<div class="metricas">${metricas.map(([i, v, e]) => `<div class="tarjeta metrica"><span class="icono-m">${i}</span><span class="valor">${v}</span><span class="etiqueta">${e}</span></div>`).join("")}</div>`;
  if (puede("admin", "coordinador")) {
    const filas = await api(`/reportes/grupos?periodo=${encodeURIComponent(actual?.clave ?? "")}`);
    html += `<section class="tarjeta"><header><h2>Desempeño por grupo</h2><span class="tenue">${esc(actual?.clave ?? "")}</span></header>
      <div class="tabla-envoltura"><table><thead><tr><th>Grupo</th><th class="num">Inscritos</th><th class="num">Aprobados</th><th class="num">Reprobados</th><th class="num">Ocupación</th></tr></thead><tbody>
      ${filas.map((f) => `<tr><td><span class="semaforo s-${f.semaforo}" title="${esc(f.semaforo)}"></span>${esc(f.materia)} · ${esc(f.grupo)}</td><td class="num">${f.inscritos}</td><td class="num">${f.aprobados}</td><td class="num">${f.reprobados}</td><td class="num">${f.ocupacion}%</td></tr>`).join("") || `<tr><td colspan="5">${vacio("▦", "Sin grupos en el periodo")}</td></tr>`}
      </tbody></table></div></section>`;
  } else {
    html += `<section class="tarjeta"><header><h2>Mis grupos</h2></header><div class="cuerpo">${tarjetasGrupos(grupos)}</div></section>`;
  }
  $("#vista").innerHTML = html;
}

async function inicioAlumno() {
  const k = await api(`/alumnos/${estado.yo.alumno_id}/kardex`);
  const enCurso = k.materias.filter((m) => m.estado === "inscrita" && m.calificacion == null);
  $("#vista").innerHTML = `
    <div class="metricas">
      <div class="tarjeta metrica"><span class="icono-m">★</span><span class="valor">${k.promedio ?? "—"}</span><span class="etiqueta">Promedio general</span></div>
      <div class="tarjeta metrica"><span class="icono-m">✓</span><span class="valor">${k.creditos_aprobados}</span><span class="etiqueta">Créditos aprobados</span></div>
      <div class="tarjeta metrica"><span class="icono-m">✎</span><span class="valor">${enCurso.length}</span><span class="etiqueta">Materias en curso</span></div>
    </div>
    <section class="tarjeta"><header><h2>En curso</h2><a class="btn chico" href="#/mi-carga">Administrar mi carga</a></header>
      ${enCurso.length ? `<div class="tabla-envoltura"><table><tbody>${enCurso.map((m) => `<tr><td><strong>${esc(m.materia)}</strong><br><small class="tenue">${esc(m.clave)} · ${m.creditos} créditos</small></td><td class="num">${esc(m.periodo)}</td></tr>`).join("")}</tbody></table></div>` : vacio("✎", "No tienes materias en curso")}
    </section>`;
}

async function alumnos() {
  const admin = puede("admin", "coordinador");
  encabezado("Alumnos", "Expedientes", admin ? '<button class="btn primario" id="nuevo-alumno">＋ Nuevo alumno</button>' : "");
  $("#vista").innerHTML = `<div class="filtros"><input id="buscar" type="search" placeholder="Buscar por nombre o matrícula…"></div>
    <section class="tarjeta"><div class="tabla-envoltura" id="tabla-alumnos"></div></section>`;
  const pintar = async () => {
    const lista = await api(`/alumnos?buscar=${encodeURIComponent($("#buscar").value)}`);
    $("#tabla-alumnos").innerHTML = lista.length ? `<table><thead><tr><th>Alumno</th><th>Correo</th><th>Teléfono</th><th>Estatus</th><th></th></tr></thead><tbody>
      ${lista.map((a) => `<tr>
        <td><div class="nombre-celda"><span class="avatar">${iniciales(a.nombre)}</span><div><strong>${esc(a.nombre)}</strong><small>${esc(a.matricula)}</small></div></div></td>
        <td>${esc(a.correo)}</td><td>${esc(a.telefono || "—")}</td>
        <td>${a.estatus === "activo" ? insignia("Activo", "verde") : insignia("Baja", "rojo")}</td>
        <td class="num"><a class="btn chico" href="#/kardex/${a.id}">Kárdex</a>
          ${admin ? `<button class="btn chico" data-editar="${a.id}">Editar</button><button class="btn chico peligro" data-borrar="${a.id}">Eliminar</button>` : ""}</td>
      </tr>`).join("")}</tbody></table>` : vacio("☺", "No hay alumnos que coincidan");
    $("#tabla-alumnos").querySelectorAll("[data-editar]").forEach((b) => b.onclick = () => editarAlumno(lista.find((a) => a.id == b.dataset.editar), pintar));
    $("#tabla-alumnos").querySelectorAll("[data-borrar]").forEach((b) => b.onclick = async () => {
      const a = lista.find((x) => x.id == b.dataset.borrar);
      if (await confirmar("Eliminar alumno", `Se eliminará el expediente de ${a.nombre} con todo su historial.`, "Eliminar")) {
        await intentar(() => api(`/alumnos/${a.id}`, { metodo: "DELETE" }), "Alumno eliminado"); pintar();
      }
    });
  };
  let espera;
  $("#buscar").oninput = () => { clearTimeout(espera); espera = setTimeout(pintar, 250); };
  if (admin) $("#nuevo-alumno").onclick = async () => {
    const d = await formulario("Nuevo alumno", [
      { nombre: "matricula", etiqueta: "Matrícula", requerido: true, ayuda: "A2026009" },
      { nombre: "nombre", etiqueta: "Nombre completo", requerido: true },
      { nombre: "correo", etiqueta: "Correo institucional", requerido: true, ayuda: "nombre@horizonte.example", tipo: "email" },
      { nombre: "telefono", etiqueta: "Teléfono" },
    ]);
    if (d) { await intentar(() => api("/alumnos", { metodo: "POST", cuerpo: d }), "Alumno registrado"); pintar(); }
  };
  await pintar();
}

async function editarAlumno(a, despues) {
  const d = await formulario(`Editar · ${a.nombre}`, [
    { nombre: "nombre", etiqueta: "Nombre", valor: a.nombre, requerido: true },
    { nombre: "correo", etiqueta: "Correo", valor: a.correo, requerido: true },
    { nombre: "telefono", etiqueta: "Teléfono", valor: a.telefono },
    { nombre: "estatus", etiqueta: "Estatus", valor: a.estatus, opciones: [["activo", "Activo"], ["baja", "Baja"]] },
  ]);
  if (d) { await intentar(() => api(`/alumnos/${a.id}`, { metodo: "PATCH", cuerpo: d }), "Cambios guardados"); despues(); }
}

function tarjetasGrupos(lista) {
  if (!lista.length) return vacio("▦", "No hay grupos");
  return `<div class="grupos">${lista.map((g) => {
    const m = estado.cache.materias[g.materia_id] || {};
    const p = estado.cache.periodos[g.periodo_id] || {};
    const pct = Math.min(100, Math.round((100 * g.inscritos) / g.cupo));
    return `<a class="tarjeta grupo" href="#/grupo/${g.id}" style="text-decoration:none;color:inherit">
      <div class="meta"><span class="clave">${esc(m.clave)} · GRUPO ${esc(g.nombre)}</span>${g.acta_cerrada ? insignia("Acta cerrada") : insignia("Abierta", "verde")}</div>
      <h3>${esc(m.nombre)}</h3>
      <div class="meta"><span>${esc(g.horario || "Sin horario")}</span><span>${esc(p.clave)}</span></div>
      <div class="barra-cupo ${pct >= 100 ? "lleno" : ""}"><i style="width:${pct}%"></i></div>
      <div class="meta"><span>${g.inscritos} de ${g.cupo} lugares</span><span>${pct}%</span></div>
    </a>`;
  }).join("")}</div>`;
}

async function grupos() {
  const admin = puede("admin", "coordinador");
  encabezado("Grupos", estado.yo.rol === "profesor" ? "Los grupos que impartes" : "Oferta académica", admin ? '<button class="btn primario" id="nuevo-grupo">＋ Abrir grupo</button>' : "");
  const { materias, periodos, actual } = await catalogos();
  $("#vista").innerHTML = `<div class="filtros"><select id="periodo">${periodos.map((p) => `<option value="${p.id}" ${p.id === actual?.id ? "selected" : ""}>Periodo ${esc(p.clave)}${p.abierto ? "" : " (cerrado)"}</option>`).join("")}</select></div><div id="lista-grupos"></div>`;
  const pintar = async () => { $("#lista-grupos").innerHTML = tarjetasGrupos(await api(`/grupos?periodo_id=${$("#periodo").value}`)); };
  $("#periodo").onchange = pintar;
  if (admin) $("#nuevo-grupo").onclick = async () => {
    const profes = await api("/profesores");
    const d = await formulario("Abrir grupo", [
      { nombre: "materia_id", etiqueta: "Materia", opciones: materias.map((m) => [m.id, `${m.clave} · ${m.nombre}`]) },
      { nombre: "periodo_id", etiqueta: "Periodo", opciones: periodos.map((p) => [p.id, p.clave]), valor: $("#periodo").value },
      { nombre: "profesor_id", etiqueta: "Profesor", opciones: profes.map((p) => [p.id, p.nombre]) },
      { nombre: "nombre", etiqueta: "Grupo", valor: "A", requerido: true },
      { nombre: "horario", etiqueta: "Horario", ayuda: "L-M-V 9:00–10:30" },
      { nombre: "cupo", etiqueta: "Cupo", tipo: "number", entero: true, valor: 30, requerido: true },
    ], { aceptar: "Abrir grupo" });
    if (d) {
      for (const k of ["materia_id", "periodo_id", "profesor_id"]) d[k] = Number(d[k]);
      d.horario = d.horario || "";
      await intentar(() => api("/grupos", { metodo: "POST", cuerpo: d }), "Grupo abierto"); pintar();
    }
  };
  await pintar();
}

async function grupo(id) {
  await catalogos();
  const lista = await api("/grupos");
  const g = lista.find((x) => x.id == id);
  if (!g) throw new Error("Ese grupo no existe o no es tuyo");
  const m = estado.cache.materias[g.materia_id];
  const profesor = estado.yo.rol === "profesor";
  const acciones = [
    !g.acta_cerrada && puede("coordinador", "profesor") ? '<button class="btn" id="cerrar-acta">Cerrar acta</button>' : "",
    puede("admin", "coordinador") ? '<button class="btn primario" id="inscribir">＋ Inscribir alumno</button>' : "",
  ].join("");
  encabezado(`${m.nombre} · ${g.nombre}`, `${m.clave} · ${estado.cache.periodos[g.periodo_id].clave} · ${g.horario || "sin horario"}`, acciones);
  const [inscripciones, todos] = await Promise.all([api(`/inscripciones?grupo_id=${g.id}`), api("/alumnos")]);
  const alumnosPorId = Object.fromEntries(todos.map((a) => [a.id, a]));
  const otros = lista.filter((x) => x.materia_id === g.materia_id && x.periodo_id === g.periodo_id && x.id !== g.id);
  $("#vista").innerHTML = `
    <div class="metricas">
      <div class="tarjeta metrica"><span class="valor">${g.inscritos}/${g.cupo}</span><span class="etiqueta">Lugares ocupados</span></div>
      <div class="tarjeta metrica"><span class="valor">${inscripciones.filter((i) => i.resultado === "aprobada").length}</span><span class="etiqueta">Aprobados</span></div>
      <div class="tarjeta metrica"><span class="valor">${inscripciones.filter((i) => i.resultado === "reprobada").length}</span><span class="etiqueta">Reprobados</span></div>
      <div class="tarjeta metrica"><span class="valor">${g.acta_cerrada ? "Cerrada" : "Abierta"}</span><span class="etiqueta">Acta de calificaciones</span></div>
    </div>
    <section class="tarjeta"><header><h2>Lista del grupo</h2>${profesor && !g.acta_cerrada ? '<span class="tenue">Escribe la calificación y presiona Enter</span>' : ""}</header>
    ${inscripciones.length ? `<div class="tabla-envoltura"><table><thead><tr><th>Alumno</th><th>Situación</th><th class="num">Calificación</th><th></th></tr></thead><tbody>
      ${inscripciones.map((i) => {
        const a = alumnosPorId[i.alumno_id] || { nombre: `Alumno ${i.alumno_id}`, matricula: "" };
        const editable = profesor && i.estado === "inscrita";
        return `<tr><td><div class="nombre-celda"><span class="avatar">${iniciales(a.nombre)}</span><div><strong>${esc(a.nombre)}</strong><small>${esc(a.matricula)}</small></div></div></td>
          <td>${resultado(i.resultado, i.estado)}</td>
          <td class="num">${editable ? `<input class="captura" type="number" min="0" max="10" step="0.1" value="${i.calificacion ?? ""}" data-ins="${i.id}" data-tiene="${i.calificacion != null}">` : nota(i.calificacion)}</td>
          <td class="num">${puede("admin", "coordinador") && i.estado === "inscrita" ? `${otros.length ? `<button class="btn chico" data-mover="${i.id}">Cambiar de grupo</button>` : ""}<button class="btn chico peligro" data-baja="${i.id}">Baja</button>` : ""}</td></tr>`;
      }).join("")}</tbody></table></div>` : vacio("☺", "Aún no hay alumnos inscritos")}
    </section>`;
  const recargar = () => grupo(id);
  document.querySelectorAll(".captura").forEach((inp) => inp.onkeydown = async (e) => {
    if (e.key !== "Enter") return;
    const valor = inp.value.trim();
    const tiene = inp.dataset.tiene === "true";
    await intentar(() => tiene
      ? api(`/calificaciones/${inp.dataset.ins}`, { metodo: "PATCH", cuerpo: { calificacion: valor } })
      : api("/calificaciones", { metodo: "POST", cuerpo: { inscripcion_id: Number(inp.dataset.ins), calificacion: valor } }), "Calificación guardada");
    recargar();
  });
  document.querySelectorAll("[data-baja]").forEach((b) => b.onclick = async () => {
    if (await confirmar("Dar de baja", "El alumno dejará de cursar esta materia.", "Dar de baja")) {
      await intentar(() => api(`/inscripciones/${b.dataset.baja}/baja`, { metodo: "POST" }), "Baja registrada"); recargar();
    }
  });
  document.querySelectorAll("[data-mover]").forEach((b) => b.onclick = async () => {
    const d = await formulario("Cambiar de grupo", [{ nombre: "grupo_id", etiqueta: "Nuevo grupo", opciones: otros.map((o) => [o.id, `Grupo ${o.nombre} · ${o.horario} (${o.inscritos}/${o.cupo})`]) }], { aceptar: "Cambiar" });
    if (d) { await intentar(() => api(`/inscripciones/${b.dataset.mover}`, { metodo: "PATCH", cuerpo: { grupo_id: Number(d.grupo_id) } }), "Alumno cambiado de grupo"); recargar(); }
  });
  $("#cerrar-acta")?.addEventListener("click", async () => {
    if (await confirmar("Cerrar acta", "Después de cerrarla ya no se capturan calificaciones en este grupo.", "Cerrar acta")) {
      await intentar(() => api(`/grupos/${g.id}/cerrar-acta`, { metodo: "POST" }), "Acta cerrada"); recargar();
    }
  });
  $("#inscribir")?.addEventListener("click", async () => {
    const ya = new Set(inscripciones.filter((i) => i.estado === "inscrita").map((i) => i.alumno_id));
    const d = await formulario("Inscribir alumno", [{ nombre: "alumno_id", etiqueta: "Alumno", opciones: todos.filter((a) => !ya.has(a.id)).map((a) => [a.id, `${a.matricula} · ${a.nombre}`]) }], { aceptar: "Inscribir" });
    if (d) { await intentar(() => api("/inscripciones", { metodo: "POST", cuerpo: { alumno_id: Number(d.alumno_id), grupo_id: g.id } }), "Alumno inscrito"); recargar(); }
  });
}

async function materias() {
  const admin = puede("admin", "coordinador");
  encabezado("Materias", "Plan de estudios", admin ? '<button class="btn primario" id="nueva-materia">＋ Nueva materia</button>' : "");
  const { materias: lista } = await catalogos();
  const porId = estado.cache.materias;
  $("#vista").innerHTML = `<section class="tarjeta"><div class="tabla-envoltura">${lista.length ? `<table><thead><tr><th>Clave</th><th>Materia</th><th class="num">Créditos</th><th>Requiere</th><th></th></tr></thead><tbody>
    ${lista.map((m) => `<tr><td><strong>${esc(m.clave)}</strong></td><td>${esc(m.nombre)}</td><td class="num">${m.creditos}</td>
      <td>${m.prerrequisito_id ? insignia(porId[m.prerrequisito_id]?.clave ?? "?", "azul") : '<span class="tenue">—</span>'}</td>
      <td class="num">${admin ? `<button class="btn chico peligro" data-borrar="${m.id}">Eliminar</button>` : ""}</td></tr>`).join("")}
    </tbody></table>` : vacio("❖", "No hay materias")}</div></section>`;
  document.querySelectorAll("[data-borrar]").forEach((b) => b.onclick = async () => {
    if (await confirmar("Eliminar materia", `Se eliminará ${porId[b.dataset.borrar].nombre}.`, "Eliminar")) {
      await intentar(() => api(`/materias/${b.dataset.borrar}`, { metodo: "DELETE" }), "Materia eliminada"); materias();
    }
  });
  if (admin) $("#nueva-materia").onclick = async () => {
    const d = await formulario("Nueva materia", [
      { nombre: "clave", etiqueta: "Clave", requerido: true, ayuda: "PRG301" },
      { nombre: "nombre", etiqueta: "Nombre", requerido: true },
      { nombre: "creditos", etiqueta: "Créditos", tipo: "number", entero: true, requerido: true, valor: 8 },
      { nombre: "prerrequisito_id", etiqueta: "Prerrequisito", opciones: [["", "Ninguno"], ...lista.map((m) => [m.id, `${m.clave} · ${m.nombre}`])] },
    ]);
    if (d) {
      d.prerrequisito_id = d.prerrequisito_id ? Number(d.prerrequisito_id) : null;
      await intentar(() => api("/materias", { metodo: "POST", cuerpo: d }), "Materia creada"); materias();
    }
  };
}

async function periodos() {
  encabezado("Periodos", "Calendario escolar", '<button class="btn primario" id="nuevo-periodo">＋ Nuevo periodo</button>');
  const lista = await api("/periodos");
  const f = (d) => new Date(`${d}T12:00`).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric" });
  $("#vista").innerHTML = `<section class="tarjeta"><div class="tabla-envoltura">${lista.length ? `<table><thead><tr><th>Periodo</th><th>Inicio</th><th>Fin</th><th>Límite de bajas</th><th>Estado</th><th></th></tr></thead><tbody>
    ${lista.map((p) => `<tr><td><strong>${esc(p.clave)}</strong></td><td>${f(p.inicio)}</td><td>${f(p.fin)}</td><td>${f(p.limite_bajas)}</td>
      <td>${p.abierto ? insignia("Abierto", "verde") : insignia("Cerrado")}</td>
      <td class="num"><button class="btn chico" data-alternar="${p.id}" data-abierto="${p.abierto}">${p.abierto ? "Cerrar" : "Reabrir"}</button></td></tr>`).join("")}
    </tbody></table>` : vacio("◷", "No hay periodos")}</div></section>`;
  document.querySelectorAll("[data-alternar]").forEach((b) => b.onclick = async () => {
    await intentar(() => api(`/periodos/${b.dataset.alternar}`, { metodo: "PATCH", cuerpo: { abierto: b.dataset.abierto !== "true" } }), "Periodo actualizado"); periodos();
  });
  $("#nuevo-periodo").onclick = async () => {
    const d = await formulario("Nuevo periodo", [
      { nombre: "clave", etiqueta: "Clave", requerido: true, ayuda: "2027-1" },
      { nombre: "inicio", etiqueta: "Inicio", tipo: "date", requerido: true },
      { nombre: "fin", etiqueta: "Fin", tipo: "date", requerido: true },
      { nombre: "limite_bajas", etiqueta: "Fecha límite de bajas", tipo: "date", requerido: true },
    ]);
    if (d) { await intentar(() => api("/periodos", { metodo: "POST", cuerpo: d }), "Periodo creado"); periodos(); }
  };
}

async function kardex(id) {
  const k = await api(`/alumnos/${id}/kardex`);
  const a = k.alumno;
  encabezado(estado.yo.rol === "alumno" ? "Mi kárdex" : "Kárdex", `${a.matricula} · ${a.correo}`);
  const porPeriodo = {};
  for (const m of k.materias) (porPeriodo[m.periodo] ||= []).push(m);
  const prom = k.promedio == null ? null : Number(k.promedio);
  $("#vista").innerHTML = `
    <section class="tarjeta kardex-cabeza">
      <span class="avatar">${iniciales(a.nombre)}</span>
      <div><h2>${esc(a.nombre)}</h2><p class="tenue" style="margin:4px 0 0">${k.creditos_aprobados} créditos aprobados · ${a.estatus === "activo" ? "Alumno activo" : "Dado de baja"}</p></div>
      <div class="anillo" style="--p:${prom == null ? 0 : prom * 10}" title="Promedio general"><span>${prom == null ? "—" : prom.toFixed(2)}</span></div>
    </section>
    ${Object.entries(porPeriodo).reverse().map(([periodo, filas]) => `
      <section class="tarjeta"><header><h2>Periodo ${esc(periodo)}</h2><span class="tenue">${filas.reduce((s, m) => s + m.creditos, 0)} créditos</span></header>
      <div class="tabla-envoltura"><table><thead><tr><th>Clave</th><th>Materia</th><th class="num">Créditos</th><th>Situación</th><th class="num">Calificación</th></tr></thead><tbody>
      ${filas.map((m) => `<tr><td><strong>${esc(m.clave)}</strong></td><td>${esc(m.materia)}</td><td class="num">${m.creditos}</td><td>${resultado(m.resultado, m.estado)}</td><td class="num">${nota(m.calificacion)}</td></tr>`).join("")}
      </tbody></table></div></section>`).join("") || `<section class="tarjeta">${vacio("★", "Todavía no hay materias en el kárdex")}</section>`}`;
}

async function miCarga() {
  encabezado("Mi carga", "Inscríbete o da de baja tus materias del periodo");
  const { actual } = await catalogos();
  if (!actual?.abierto) { $("#vista").innerHTML = `<section class="tarjeta">${vacio("◷", "No hay un periodo abierto para inscripciones")}</section>`; return; }
  const [ofertas, mias] = await Promise.all([api(`/grupos?periodo_id=${actual.id}`), api("/inscripciones")]);
  const gruposPorId = Object.fromEntries(ofertas.map((g) => [g.id, g]));
  const actuales = mias.filter((i) => gruposPorId[i.grupo_id] && i.estado === "inscrita");
  const tomadas = new Set(actuales.map((i) => gruposPorId[i.grupo_id].materia_id));
  const creditos = actuales.reduce((s, i) => s + (estado.cache.materias[gruposPorId[i.grupo_id].materia_id]?.creditos || 0), 0);
  $("#vista").innerHTML = `
    <section class="tarjeta"><header><h2>Inscritas en ${esc(actual.clave)}</h2>${insignia(`${creditos} créditos`, "azul")}</header>
      ${actuales.length ? `<div class="tabla-envoltura"><table><tbody>${actuales.map((i) => {
        const g = gruposPorId[i.grupo_id]; const m = estado.cache.materias[g.materia_id];
        return `<tr><td><strong>${esc(m.nombre)}</strong><br><small class="tenue">${esc(m.clave)} · Grupo ${esc(g.nombre)} · ${esc(g.horario)}</small></td><td>${resultado(i.resultado, i.estado)}</td>
          <td class="num">${i.calificacion == null ? `<button class="btn chico peligro" data-baja="${i.id}">Dar de baja</button>` : nota(i.calificacion)}</td></tr>`;
      }).join("")}</tbody></table></div>` : vacio("✎", "Aún no te inscribes a ninguna materia")}
    </section>
    <section class="tarjeta"><header><h2>Oferta del periodo</h2><span class="tenue">Bajas hasta el ${new Date(`${actual.limite_bajas}T12:00`).toLocaleDateString("es-MX", { day: "numeric", month: "long" })}</span></header>
      <div class="cuerpo"><div class="grupos">${ofertas.filter((g) => !tomadas.has(g.materia_id)).map((g) => {
        const m = estado.cache.materias[g.materia_id]; const lleno = g.inscritos >= g.cupo;
        const previa = m.prerrequisito_id ? estado.cache.materias[m.prerrequisito_id] : null;
        return `<div class="tarjeta grupo" style="cursor:default"><div class="meta"><span class="clave">${esc(m.clave)} · GRUPO ${esc(g.nombre)}</span>${insignia(`${m.creditos} cr.`)}</div>
          <h3>${esc(m.nombre)}</h3><div class="meta"><span>${esc(g.horario)}</span><span>${g.inscritos}/${g.cupo}</span></div>
          ${previa ? `<small class="tenue">Requiere ${esc(previa.nombre)}</small>` : ""}
          <button class="btn ${lleno ? "" : "primario"}" data-inscribir="${g.id}" ${lleno ? "disabled" : ""}>${lleno ? "Grupo lleno" : "Inscribirme"}</button></div>`;
      }).join("") || vacio("✓", "Ya tomaste todas las materias ofertadas")}</div></div>
    </section>`;
  document.querySelectorAll("[data-inscribir]").forEach((b) => b.onclick = async () => {
    await intentar(() => api("/inscripciones", { metodo: "POST", cuerpo: { alumno_id: estado.yo.alumno_id, grupo_id: Number(b.dataset.inscribir) } }), "¡Listo! Quedaste inscrito"); miCarga();
  });
  document.querySelectorAll("[data-baja]").forEach((b) => b.onclick = async () => {
    if (await confirmar("Dar de baja la materia", "Dejarás de cursarla en este periodo.", "Dar de baja")) {
      await intentar(() => api(`/inscripciones/${b.dataset.baja}/baja`, { metodo: "POST" }), "Materia dada de baja"); miCarga();
    }
  });
}

// ---------- Sesión ----------
async function entrar(token) {
  estado.token = token.replace(/^Bearer\s+/i, "").trim();
  try {
    estado.yo = await api("/yo");
  } catch (e) {
    estado.token = null; aviso(e.message || "Token inválido", "error"); return mostrarEntrada();
  }
  guardar("escolar-token", estado.token);
  $("#entrada").hidden = true;
  $("#app").hidden = false;
  $("#perfil-nombre").textContent = estado.yo.nombre;
  $("#perfil-rol").textContent = ROL[estado.yo.rol];
  $("#avatar").innerHTML = iniciales(estado.yo.nombre);
  navegar();
}

function salir() {
  estado.token = null; estado.yo = null; guardar("escolar-token", null);
  mostrarEntrada();
}

async function mostrarEntrada() {
  $("#app").hidden = true;
  $("#entrada").hidden = false;
  const cuentas = await fetch("/demo/usuarios").then((r) => r.json()).catch(() => []);
  $("#cuentas-demo").innerHTML = cuentas.map((c) => `<button class="cuenta" data-token="${esc(c.token)}"><span class="avatar">${iniciales(c.nombre)}</span><span><strong>${esc(c.nombre)}</strong><small>${esc(ROL[c.rol] || c.rol)}</small></span></button>`).join("");
  document.querySelectorAll(".cuenta").forEach((b) => b.onclick = () => entrar(b.dataset.token));
}

function aplicarTema(t) {
  if (t) document.documentElement.dataset.tema = t; else delete document.documentElement.dataset.tema;
}

$("#form-token").onsubmit = (e) => { e.preventDefault(); entrar($("#token").value); };
$("#salir").onclick = salir;
$("#abrir-menu").onclick = () => $(".lateral").classList.toggle("abierto");
$("#tema").onclick = () => {
  const oscuro = document.documentElement.dataset.tema ? document.documentElement.dataset.tema === "oscuro" : matchMedia("(prefers-color-scheme: dark)").matches;
  const nuevo = oscuro ? "claro" : "oscuro";
  aplicarTema(nuevo); guardar("escolar-tema", nuevo);
};
window.addEventListener("hashchange", () => estado.yo && navegar());

aplicarTema(leer("escolar-tema"));
const guardado = leer("escolar-token");
guardado ? entrar(guardado) : mostrarEntrada();
