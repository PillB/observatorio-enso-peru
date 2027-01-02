// «En lugar de la papa»: la vista, dentro de «De dónde llega». Las cuentas son de sustitutos-modelo.js, las frases vienen firmadas en el documento y el dibujo es de sustitutos-vistas.js.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { cuantoHay, precios, raices, recomendado, tabla } from './sustitutos-vistas.js';

export const elegido = (e) => e.sustitutos.l.find((x) => x.id === e.alimento);
/** «Cuesta cerca de la tercera parte» y «no alcanzan» resaltan a la vez: una sola mitad aconseja mal. */
const MITADES = /(cerca de la \p{L}+ parte|menos de la mitad|no alcanzan)/u;
const conLasDos = (titular) => titular.split(MITADES).map((s, i) => (i % 2 ? html`<strong>${s}</strong>` : s));
export function pagina(e, mide) {
  const x = elegido(e), { titular, kilo, arroz, olluco, falta } = x.frases, suyo = x.suya.nombre.toLowerCase(), segunda = [kilo, arroz, olluco].filter(Boolean).join(' ');
  return html`<section class="tb-panel cad-panel sus-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${fechaCorta(x.desde)} a ${fechaCorta(x.hasta)}</p><h2 class="cad-pregunta">¿Cuánto cuesta lo que va en lugar de la ${suyo}, y cuánto hay?</h2><p class="cad-respuesta" data-desde="1">${conLasDos(titular)}</p>${segunda ? html`<p class="cad-segunda" data-desde="2">${segunda}</p>` : ''}</div>
    <div class="sus-junto"><div>${precios(x)}${recomendado(x)}</div><div><p class="sus-titulo" data-desde="1"><b>Cuánto llega a Lima</b> toneladas por semana</p>${cuantoHay(x, mide)}${raices(x)}<p class="sus-dice" data-desde="3">${falta}</p></div></div></section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(x)}<p data-desde="3">El kilo es el promedio de las variedades de cada comida al por mayor en Lima, salvo donde se nombra una. Las calorías son las de la parte que se come. Las toneladas del plátano son las de todos los plátanos. «Lo más que llegó» es el promedio de cuatro semanas seguidas, de camote y yuca juntos, desde 2019.</p></details>
  <p class="tb-nota" data-desde="1">Fuentes: ${x.fuentes.map((f, i) => html`${i ? '; ' : ''}${enlace(f.url, f.institucion)}`)}.</p>`;
}
