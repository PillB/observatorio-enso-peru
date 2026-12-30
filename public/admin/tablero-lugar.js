// El lugar de un hecho se busca por su nombre. El código del INEI se llena solo: escribirlo de memoria ponía el hecho en otro distrito.
import { h, lugaresDeNivel } from './tablero-piezas.js';

const PAIS = { codigo: 'PE', nombre: 'Perú' };
const LARGO = { departamento: 2, provincia: 4, distrito: 6 };

/** Le pone el buscador al grupo «Lugar». Sin el nomenclátor (no cargó) quedan el código y el nombre, que se pueden escribir. */
export function conBuscador(grupo, id) {
  const de = (campo) => grupo.nodo.querySelector(`[id="${id}.${campo}"]`);
  const nivel = de('nivel'), codigo = de('codigo'), nombre = de('nombre'), busca = `${id}.buscar`;
  const lista = h('datalist', { id: `${busca}-l` });
  const campo = h('input', { id: busca, type: 'text', list: `${busca}-l`, autocomplete: 'off', 'aria-describedby': `${busca}-a` });
  const caja = h('div', { class: 'tc-campo' }, h('label', { class: 'tc-etiqueta', for: busca }, 'Buscar el lugar'),
    h('p', { class: 'tc-ayuda', id: `${busca}-a` }, 'Escriba el nombre y elija de la lista: llena el código y el nombre.'), campo, lista);
  let lugares = [];

  const pone = (l) => { codigo.value = l.codigo; nombre.value = l.nombre; };
  function alNivel() {
    lugares = lugaresDeNivel(nivel.value);
    caja.hidden = !lugares.length;
    lista.replaceChildren(...lugares.map((l) => h('option', { value: l.etiqueta })));
  }
  /** Lo que valía para otro alcance ya no vale: «Piura» distrito no es «Piura» departamento. */
  function cambiaNivel() {
    alNivel();
    campo.value = '';
    if (nivel.value === 'nacional') pone(PAIS);
    else if (codigo.value === PAIS.codigo || (LARGO[nivel.value] && codigo.value.length !== LARGO[nivel.value])) pone({ codigo: '', nombre: '' });
  }
  const elige = (cual) => { const l = lugares.find(cual); if (l) pone(l); };
  nivel.addEventListener('change', cambiaNivel);
  campo.addEventListener('input', () => elige((l) => l.etiqueta === campo.value));
  codigo.addEventListener('change', () => elige((l) => l.codigo === codigo.value.trim()));
  alNivel();
  nivel.closest('[data-campo]').after(caja);
  return grupo;
}
