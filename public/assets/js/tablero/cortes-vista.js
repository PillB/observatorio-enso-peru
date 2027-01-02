// El detalle de «Agua», en dos pestañas: el resumen por zonas, y el mapa con el horario. Solo dibuja; qué dice lo decide
// cortes.js y el mapa lo calcula cortes-geo.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { joinEs } from '../lib/lista.js';
import { avance, COLORES, deCuandoACuando, SIN_COLOR, momento } from './cortes.js';
import { mapas } from './cortes-geo.js';
import { chip, hora } from './piezas.js';
import { DIA, diaLima, diaSemana, ms } from './tiempo.js';

const color = (rango) => (rango === SIN_COLOR ? chip('conteo', 'Sin nivel') : chip(`r${rango}`, COLORES[rango]));
const relleno = (rango) => (rango === SIN_COLOR ? 'tb-zn' : `tb-z${rango}`);
const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const mayuscula = (x) => x.charAt(0).toUpperCase() + x.slice(1);
/** «mejoramiento/rehabilitación» puede seguir en otro renglón después de la barra: con la letra grande se partía por la mitad de una palabra. */
const conBarras = (x) => x.split('/').map((p, i) => (i ? html`/<wbr>${p}` : p));
/** «4515 conexiones», «4515 conexiones o más» si a algún corte le falta la cifra, o que no hay ninguna. */
const conexiones = ({ conexiones: k, parcial }) => (k === null ? 'conexiones sin dato' : `${n(k, 'conexión', 'conexiones')}${parcial ? ' o más' : ''}`);
const cifra = (v) => (v === null ? 'Sin dato' : fmtNumber(v));

// --- Resumen ------------------------------------------------------------------------------------------------------

/** Unas horas que suman las de otro corte se explican: un corte de 21 días con «35 días» al lado parece un error. */
const CON_OTRO = 'contando otro corte seguido en la misma zona';
const registros = ({ registros: k }) => `${fmtNumber(k)} registros seguidos de la misma zona`;
const conOtro = (c) => (c.tramo ? `, ${deCuandoACuando(c.tramo)}, en ${registros(c.tramo)}` : `, ${CON_OTRO}`);
const dato = (grande, texto, nota) => html`<li class="tb-dato"><b>${grande}</b> <strong>${texto}</strong> <span>${nota}</span></li>`;

/** Lo que ya pasó va aparte de lo anunciado: «35 días» solo parecía que ya habían pasado 35, y eran 29. */
function elMasLargo({ tramo, distrito, seguidas, fin }, ahora) {
  if (!tramo) return dato(seguidas >= 48 ? `${Math.round(seguidas / 24)} días` : `${fmtNumber(seguidas, 1)} h`, `en ${distrito}`, `el más largo, con lo anunciado, ${CON_OTRO}; vuelve ${momento(fin, ahora)}`);
  const { total, fechas, van, faltan } = avance(tramo, ahora);
  return dato(total, `en ${distrito}, ${fechas}`, `el más largo: ${/^1 /.test(van) ? 'va' : 'van'} ${van} y ${/^1 /.test(faltan) ? 'falta' : 'faltan'} ${faltan}, según lo anunciado${tramo.registros > 1 ? `; junta ${registros(tramo)}` : ''}`);
}

const datos = (v, ahora) => html`<ul class="tb-datos">
  ${dato(fmtNumber(v.rojos), v.rojos === 1 ? 'corte en rojo' : 'cortes en rojo', v.sinHoras ? `más de 8 horas seguidas, o sin horas conocidas (${fmtNumber(v.sinHoras)})` : 'más de 8 horas seguidas')}
  ${v.mayor ? dato(fmtNumber(v.mayor.conexiones), `conexiones en ${v.mayor.distrito}`, `el corte más grande; vuelve ${momento(v.mayor.fin, ahora)}`) : ''}
  ${v.largo ? elMasLargo(v.largo, ahora) : ''}
  ${v.cuantosAnunciados === null ? '' : dato(fmtNumber(v.cuantosAnunciados), 'cortes anunciados', 'empiezan en los próximos 4 días')}</ul>`;

const barra = (valor, mayor, rango) => html`<svg class="tb-barra" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true"><rect class="${relleno(rango)}" width="${valor ? Math.max(2, Math.round(100 * valor / mayor)) : 0}" height="8"/></svg>`;

const linea = (mayor, ahora) => (l) => html`<li>${color(l.rango)}<span><strong>${l.distrito}</strong>${l.cuantos > 1 ? ` (${l.cuantos} cortes)` : ''}<span class="tb-linea">${conBarras(mayuscula(l.causas.join('; ')))}. <span class="tb-junto">Vuelve ${momento(l.fin, ahora)}</span></span></span>${barra(l.conexiones, mayor, l.rango)}<b>${cifra(l.conexiones)}${l.parcial ? ' o más' : ''}</b></li>`;

const zona = (mayor, ahora) => (z) => html`<section class="tb-zona"><h3>${z.nombre} <span class="tb-nota">${n(z.cortes, 'corte', 'cortes')} · ${conexiones(z)}</span></h3><ul>${z.lineas.map(linea(mayor, ahora))}</ul></section>`;

const anunciado = (ahora) => (c) => html`<li>${color(c.rango)}<span><strong>${c.distrito}</strong>${c.dentro && c.dentro !== c.distrito ? html` <span class="tb-fuente">${c.dentro}</span>` : ''}<span class="tb-linea">${mayuscula(momento(c.inicio, ahora))} a ${momento(c.fin, ahora)}. ${conBarras(mayuscula(c.causa))}</span></span><b>${cifra(c.conexiones)}</b></li>`;

function resumen(v, ahora) {
  const mayor = Math.max(1, ...v.zonas.flatMap((z) => z.lineas.map((l) => l.conexiones ?? 0)));
  return html`${datos(v, ahora)}<div class="tb-zonas-agua">${v.zonas.map(zona(mayor, ahora))}
    ${v.anunciados.length ? html`<section class="tb-zona tb-vienen"><h3>Lo que viene <span class="tb-nota" data-desde="2">los anunciados más grandes, en conexiones</span></h3><ul>${v.anunciados.map(anunciado(ahora))}</ul></section>` : ''}</div>`;
}

// --- Mapa y horario -----------------------------------------------------------------------------------------------

/** Como en los demás mapas, lo que no se sabe va con la trama de tablero/index.html. */
const TRAMA = html`class="tb-zsd" fill="url(#tb-trama-m) #c3ccd6"`;
const mapa = (m) => html`<figure class="${m.titulo ? 'tb-recuadro' : 'tb-pais'}">${m.titulo ? html`<figcaption>${m.titulo}</figcaption>` : ''}
  <svg viewBox="${m.marco.x} ${m.marco.y} ${m.marco.ancho} ${m.marco.alto}" role="img" aria-label="${m.titulo || 'Departamentos'}: ${m.nombres.map((x) => x.texto).join(', ')}">
  ${m.zonas.map((z) => html`<path data-${z.toca[0]}="${z.toca[1]}" d="${z.d}" ${z.calla ? TRAMA : html`class="${z.rango === undefined ? 'tb-z' : relleno(z.rango)}"`}/>`)}
  ${m.nombres.map((x) => html`<text x="${x.x}" y="${x.y}" font-size="${m.letra}" stroke-width="${m.letra / 5}">${x.texto}</text>`)}</svg></figure>`;

const LEYENDA = [[3, 'más de 8 horas, o imprevisto sin horas conocidas'], [2, '6 a 8 horas, distrito denso'], [1, '6 a 8 horas, o 4 a 6 en uno denso'], [0, 'menos que eso'], [SIN_COLOR, 'hay corte, pero falta un dato para el color']];

/** Días que abarca el horario, desde las 00:00 de hoy. */
const DIAS = 3;
const VENTANA = DIAS * DIA;
const pct = (x) => `${Math.round(1000 * x) / 10}%`;

function franja(c, desde, ahora) {
  const a = Math.max(0, (c.inicio - desde) / VENTANA), b = Math.min(1, (c.fin - desde) / VENTANA), aqui = pct((ahora - desde) / VENTANA);
  return html`<svg class="tb-franja-hora" aria-hidden="true"><line x1="${aqui}" x2="${aqui}" y1="0" y2="100%"/><rect class="${relleno(c.rango)}" x="${pct(a)}" width="${pct(Math.max(0.005, b - a))}" y="4" height="12" rx="4"/>
    ${c.inicio < desde ? html`<text x="0.5%" y="14">◂</text>` : ''}${c.fin > desde + VENTANA ? html`<text x="99.5%" y="14" text-anchor="end">▸</text>` : ''}</svg>`;
}

const fila = (desde, ahora) => (c) => html`<tr data-id="${c.id}" data-cae="${c.codigo}"><td>${color(c.rango)}</td><th scope="row">${c.distrito}<span class="tb-linea">${[c.dentro !== c.distrito && c.dentro, c.direccion].filter(Boolean).join(' · ')}</span></th><td>${franja(c, desde, ahora)}<span class="tb-linea">Desde ${momento(c.inicio, ahora)}${c.horas ? `; ${c.horas}${c.juntado ? conOtro(c) : ''}` : ''}</span></td><td class="${c.conexiones === null ? '' : 'tb-con'}"><b>${cifra(c.conexiones)}</b></td><td>${momento(c.fin, ahora)}</td></tr>`;

function horario(v, ahora) {
  const desde = ms(`${diaLima(ahora)}T00:00:00-05:00`);
  const dias = Array.from({ length: DIAS }, (_, k) => html`<text x="${pct(k / DIAS)}" y="13">${['hoy', 'mañana'][k] || diaSemana(diaLima(desde + k * DIA))}</text>`);
  return html`<table class="tb-tabla tb-horario"><thead><tr><th scope="col">Nivel</th><th scope="col">Distrito</th><th scope="col"><span class="visually-hidden">Horario</span><svg class="tb-franja-hora" aria-hidden="true">${dias}</svg></th><th scope="col">Conexiones</th><th scope="col">Vuelve</th></tr></thead><tbody>${v.curso.map(fila(desde, ahora))}</tbody></table>`;
}

/** ``zoom``: pone estos dos dibujos como el paso del país de un mapa que se acerca (zoom.js); sin él, van fijos. */
function conMapa(v, geo, ahora, zoom) {
  const hechos = mapas(geo, v.curso, v.callan);
  if (zoom) return zoom(hechos.length ? html`<div class="tb-mapas${hechos.length > 1 ? '' : ' tb-uno'}">${hechos.map(mapa)}</div>` : null, horario(v, ahora));
  return html`<div class="tb-mapa-hora"><div class="tb-mapas">${hechos.length ? hechos.map(mapa) : html`<p>${geo.falla ? 'El mapa no llegó. Se vuelve a pedir en un minuto; el horario no depende de él.' : 'Cargando el mapa…'}</p>`}
    <ul class="tb-leyenda">${LEYENDA.map(([r, texto]) => html`<li>${color(r)} ${texto}</li>`)}${v.callan.length ? html`<li><i class="tb-cuadro tb-m-sd"></i> Sin dato: la empresa no anota sus cortes</li>` : ''}</ul></div>${horario(v, ahora)}</div>`;
}

// --- Las dos pestañas ---------------------------------------------------------------------------------------------

export const PESTANAS = [['resumen', 'Resumen'], ['mapa', 'Mapa y horario']];

function frase(v) {
  if (!v.curso.length) return 'Ningún corte de agua en curso en el registro';
  const total = v.conexiones === null ? '' : ` ${v.curso.length === 1 ? 'deja' : 'dejan'} ${conexiones(v)} sin servicio`;
  return `${n(v.curso.length, 'corte en curso', 'cortes en curso')}${total}`;
}

const cuantosImprevistos = ({ curso, imprevistos }) => (imprevistos === curso.length ? 'Todos son imprevistos' : `${fmtNumber(imprevistos)} de ${fmtNumber(curso.length)} son imprevistos`);

function notas(v) {
  const sin = v.curso.filter((c) => !c.preciso).length;
  return [v.curso.length ? cuantosImprevistos(v) : '', sin ? `${fmtNumber(sin)} sin distrito` : '', v.sinCifra ? `${fmtNumber(v.sinCifra)} sin cifra de conexiones` : ''].filter(Boolean).join('; ');
}

/** «Sin dato de Ica y Piura»: va arriba, porque lo que no sale en la lista ni en el mapa se lee como que no hay. */
const noSeSabe = ({ callan }) => (callan.length ? html`<p class="tb-nota" data-desde="1"><strong>Sin dato de ${joinEs(callan.map((x) => x.nombre))}.</strong> ${callan.map((x) => html`<span class="tb-linea">${x.nombre}: ${x.motivo}.</span>`)}</p>` : '');

export function vistaCortes(v, ahora, { pestana = 'resumen', geo = {}, zoom = null } = {}) {
  return html`<div class="tb-agua"><div class="tb-agua-cab"><p><strong>${frase(v)}</strong>${notas(v) ? html` <span class="tb-linea">${notas(v)}.</span>` : ''}</p>
    <div class="tb-pestanas" role="group" aria-label="Vista de los cortes">${PESTANAS.map(([id, texto]) => html`<button type="button" class="tb-btn" data-agua="${id}" aria-pressed="${String(id === pestana)}">${texto}</button>`)}</div></div>
    ${noSeSabe(v)}${pestana === 'mapa' ? conMapa(v, geo, ahora, zoom) : resumen(v, ahora)}
    <p class="tb-nota" data-desde="1">Fuente: registro de interrupciones de la SUNASS, ${hora(v.hora, ahora)}. Color del equipo, no oficial. <span data-desde="3">El retorno es el que anuncia la empresa.${v.curso.some((c) => c.juntado) ? ' Los registros seguidos de una misma zona se cuentan como un solo corte.' : ''} Una conexión no es una persona. El registro junta al Callao con Lima; aquí se cuentan aparte cuando ya se conoce el distrito del corte.</span></p></div>`;
}
