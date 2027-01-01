// Cómo se llama cada lugar. «Lima» es la ciudad a la que llega todo, una región que siembra y una provincia: cada vez se dice cuál.
import { lista } from '../publico/alimentos-modelo.js';

const LIMA = '15', PROVINCIA_LIMA = '1501';
export const esLima = (x) => x.lugar === LIMA;
/** En una fila o un título. */
export const nombreDe = (x) => (x.resto ? 'Otras, o sin decir cuál' : esLima(x) ? 'Región Lima' : x.lugar === PROVINCIA_LIMA ? 'Lima (provincia)' : x.nombre);
/** Dentro de una frase. */
export const laZona = (x) => (esLima(x) ? 'la región Lima' : x.nombre);
export const nombresDe = (l) => lista(l.map(laZona));
/** Para abrir una frase con quien dejó de mandar: con su verbo. */
export const quien = (z) => (esLima(z) ? { es: 'los valles de la región Lima', mandan: 'mandaron', suelen: 'suelen' } : { es: z.nombre, mandan: 'mandó', suelen: 'suele' });

const ARTICULO = { Papa: 'la', Cebolla: 'la', Zanahoria: 'la', Limón: 'el', Tomate: 'el' };
/** «la papa»; uno que no está en la lista va sin artículo, y no con el equivocado. */
export const conArticulo = (alimento) => [ARTICULO[alimento], alimento.toLowerCase()].filter(Boolean).join(' ');
