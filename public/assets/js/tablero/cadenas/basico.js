// «Comer lo básico»: la vista. Es el final del camino: cuánto cuestan los alimentos, todos juntos, en los mercados de cada departamento.
import { html } from '../../lib/dom.js';
import { DEP_NAMES } from '../../lib/departamentos.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { calla, enSoles, LAS_FAMILIAS, QUE_ES, segunda, semanas, titular, yaPaso } from './basico-dice.js';
import { mirado } from './basico-modelo.js';
import { clave, claveDelMapa, filas, tabla, tubo } from './basico-vistas.js';

export const elegido = (e) => mirado(e.basico, e.depto);
/** Los que no tienen renglón, con su nombre. */
const faltan = ({ l }) => Object.entries(DEP_NAMES).filter(([id]) => !l.some((x) => x.id === id)).map(([, nombre]) => nombre).join(', ').replace(/, ([^,]+)$/, ' y $1');
/** Con la cuenta en soles, los dos porcentajes ya están en el dibujo: sus frases van solo con detalle. */
function lasFrases(m, x) {
  const plata = enSoles(x), nivel = plata ? '4' : '1';
  return html`${plata ? html`<p class="bas-soles" data-desde="1">${plata}</p><p class="bas-familias" data-desde="1">${LAS_FAMILIAS}</p>` : ''}<p data-desde="${nivel}">${m.con.length ? yaPaso(x) : ''}</p>${x.dicho && m.con.length ? html`<p data-desde="${nivel}">${x.dicho}</p>` : html`<p data-desde="1">${calla(x)}</p>`}`;
}
export function pagina(e, mide) {
  const m = e.basico, x = elegido(e), dos = segunda(m);
  return html`<section class="tb-panel cad-panel bas-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${m.yaFue ? `Cuatro semanas al ${fechaCorta(m.yaFue.hasta)}` : semanas(m.viene)}</p><h2 class="cad-pregunta">¿Cuánto subió lo básico en los mercados, y cuánto costaría en las próximas cuatro semanas?</h2><p class="cad-respuesta" data-desde="1">${titular(m, x)}</p>${dos ? html`<p class="cad-segunda" data-desde="2">${dos}</p>` : ''} <p class="bas-que-es" data-desde="1">${QUE_ES}</p></div>
    <div class="bas-junto"><div class="bas-donde"><div class="bas-mapa" data-aparte></div>${claveDelMapa(m)}</div><div class="bas-suyo"><h3>${x.nombre}</h3>${tubo(m, x, mide)}${lasFrases(m, x)}</div>
      <div class="bas-todos">${filas(m, x.id)}</div>${clave(m)}</div></section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(m)}<p data-desde="3">De cada alimento se cuentan los kilos que los hogares compran al año. Los kilos no cambian: cambia el precio en el puesto. «Lo ordinario» es entre cuánto cambiaron 8 de cada 10 veces esas cuatro semanas. Lo que costaría es un rango: el cambio quedó dentro cerca de 8 de cada 10 veces.</p></details>
  <p class="tb-nota" data-desde="1">${faltan(m) ? `Sin dato: ${faltan(m)}. ` : ''}Fuentes: ${e.fuentes.puesto ? html`${enlace(e.fuentes.puesto.url, e.fuentes.puesto.institucion)}; ` : ''}INEI, Enaho 2025${enSoles(x) ? '; INEI, Enaho 2022 a 2024' : ''}.</p>`;
}
