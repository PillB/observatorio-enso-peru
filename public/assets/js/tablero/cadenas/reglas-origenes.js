// K10: de dónde salió lo que llegó.
import { dentro, exige, ordenados, unicos } from './reglas-base.js';

/** Hasta qué parte de una semana puede venir sin departamento, en %. Y el Perú continental, para que un punto mal escrito no caiga en otro país. */
const SIN_LUGAR = 10, PERU = { lat: [-18.4, 0], lon: [-81.4, -68.6] };
const suma = (l, i) => l.reduce((s, x) => s + (x.serie[i] ?? 0), 0);
function lugar(l, digitos, largo, donde) {
  exige(new RegExp(`^\\d{${digitos}}$`).test(l.lugar) && l.nombre && dentro(l.lat, PERU.lat) && dentro(l.lon, PERU.lon), 'K10', `${donde}: «${l.lugar}» vino sin su nombre, su punto en el mapa o con otro código`);
  exige([l.serie, l.usual].every((s) => s?.length === largo && s.every((v) => v === null || v >= 0)), 'K10', `${donde}: «${l.nombre}» trae otra cantidad de semanas o toneladas negativas`);
}
/** ``atras``: las mismas semanas de un año antes, de dos… */
const esAtras = (x, largo) => x.atras === undefined || (Array.isArray(x.atras) && x.atras.every((l) => l?.length === largo && l.every((v) => v === null || v >= 0)));

/** De dónde salió lo que llegó. Es una cuenta y no un efecto: los departamentos y lo que vino sin lugar dan el total, y ninguna provincia pasa a su departamento.
 *  Cada cifra viene redondeada a la tonelada: se perdona media por sumando. */
/** ``suele``: de cada 10 veces, 8 el alimento se aparta de lo usual entre estos dos números, en %. Dentro de ahí no es noticia. */
const esSuele = (s) => s === undefined || Object.entries(s).every(([n, r]) => Number(n) > 0 && (r === null || (r.length === 2 && ordenados(r) && r[0] >= -100)));
export function origen(o, nodos) {
  const donde = `el origen de «${o.nodo}»`, suNodo = nodos.find((n) => n.id === o.nodo), serie = new Map(suNodo?.serie), deps = o.departamentos, provs = o.provincias;
  exige(suNodo?.grupo === 'abasto' && o.sinLugar?.length === o.semanas?.length, 'K10', `${donde} no es de toneladas, o no dice cuántas vinieron sin lugar cada semana`);
  exige([o, ...(deps ?? [])].every((x) => esAtras(x, o.semanas.length)), 'K10', `${donde} trae otra cantidad de semanas en los años anteriores`);
  exige(esSuele(o.suele), 'K10', `${donde} no dice bien entre cuánto y cuánto suele moverse`);
  exige(serie.size > 0 && o.semanas?.length > 0 && o.semanas.every((f, i) => serie.has(f) && (i === 0 || o.semanas[i - 1] < f)), 'K10', `${donde} trae semanas que su total no tiene`);
  [[deps, 2], [provs, 4]].forEach(([l, digitos]) => { exige(Array.isArray(l) && unicos(l.map((x) => x.lugar)), 'K10', `${donde} repite un lugar`); l.forEach((x) => lugar(x, digitos, o.semanas.length, donde)); });
  exige(provs.every((p) => deps.some((d) => p.lugar.startsWith(d.lugar))), 'K10', `${donde} trae una provincia sin su departamento`);
  o.semanas.forEach((f, i) => {
    const llego = serie.get(f), sin = o.sinLugar[i] ?? 0, dan = suma(deps, i) + sin;
    exige(llego === null || (sin >= 0 && sin <= Math.max(1, llego * SIN_LUGAR / 100)), 'K10', `${donde}, ${f}: ${sin} toneladas sin lugar de ${llego}`);
    exige(llego === null || Math.abs(dan - llego) <= 1 + deps.length / 2, 'K10', `${donde}, ${f}: los departamentos suman ${dan} y llegaron ${llego}`);
    exige(deps.every((d) => suma(provs.filter((p) => p.lugar.startsWith(d.lugar)), i) <= (d.serie[i] ?? 0) + 1 + provs.length / 2), 'K10', `${donde}, ${f}: unas provincias suman más que su departamento`);
  });
}
