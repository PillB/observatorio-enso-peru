// Qué se puede medir en cada tema: la lista de donde salen los indicadores listos y las fórmulas de cada persona. Aquí solo se
// describe cada medida; los datos llegan en las filas de modelo1.js. Para agregar una, una línea: su tema sale de su fila.
import { CON_VENTANA } from './modelo1.js';
import { temaDeFila } from './temas.js';

/** Los lugares que se cuentan: su nombre y cuántos deberían venir, para decir cuántos faltan. Con ``null`` no se sabe. */
const LUGAR = {
  departamento: { uno: 'departamento', varios: 'departamentos', todos: 'los departamentos', hay: 25 },
  provincia: { uno: 'provincia', varios: 'provincias', todos: 'las provincias', hay: 196 },
  distrito: { uno: 'distrito', varios: 'distritos', todos: 'los distritos', hay: null },
  ciudad: { uno: 'ciudad', varios: 'ciudades', todos: 'las ciudades', hay: 26 },
  estacion: { uno: 'estación de río', varios: 'estaciones de río', todos: 'las estaciones de río', hay: null },
  embalse: { uno: 'embalse', varios: 'embalses', todos: 'los embalses', hay: null },
};

/** ``que``: lo que cuenta, en plural, como sigue a un número. ``tipo``: conteo, porcentaje, tasa o nivel (el color de una institución).
 * ``por``: en qué lugares llega; sin él, solo el total del país. ``pais``: si la fuente publica ese total. ``parte``: de qué es parte su
 * denominador, y ``asi``, qué cumple esa parte. ``nota``: lo que hay que saber de ella, al tocarla. ``habitantes``: de dónde sale la población para dar casos por habitante (POBLACIONES); sin él, no tiene sentido darlos.
 * ``boletin``: sale por semana o por mes. ``total``: la familia que dice cuántos lugares hay en una lista de solo los que tienen aviso.
 * ``saca``: cuál de SACA lee su valor, si no es el de la fila. ``algunos``: qué decir donde no llega, si no se espera en todos los lugares; ``ninguno``: lo mismo si el total del país es cero.
 * ``alMenos``: la cifra es un mínimo; sirve para sumar y contar, no para dividir ni comparar con ayer. ``sitio``: el
 * único lugar que se mide, si no es el país. ``unidad``: va con la cifra al explicar su color. ``serie``: trae su historia (serie.js): ``true`` si sus semanas se suman, y 'promedio' si no. ``anual``: también la del año pasado. ``mejora``: subir es bueno, como en las camas libres. ``pide``: el límite con que empieza una fórmula que lo necesita. ``ya``: el
 * número de siempre (temas.js) que ya la muestra; repetirla entre los listos confundiría. */
function medida(fila, id, que, { por, ambito, familia, ...mas } = {}) {
  const lugar = por && { ...LUGAR[por], id: por, ambito: ambito || por };
  return { id, tema: temaDeFila(fila), fila, familia: familia || id, que, capa: DE_FILA[fila] || 'coinciden', tipo: 'conteo', certeza: 'ocurre', pais: true, lugar: lugar || null, ...mas };
}
/** La capa que va debajo de los pines. La de un tema sin capa propia es «Dónde coinciden». */
const DE_FILA = { salud: 'dengue', lluvia: 'lluvia', rios: 'rios', quebradas: 'quebradas', agua: 'agua', luz: 'luz', transporte: 'transporte', combustible: 'combustible' };

/** La población con que el CDC publica su incidencia viene junto a los casos. La del censo es la del mapa. No son iguales: con la
 * del censo, los mismos casos de dengue darían 593 por 100 000 y el CDC publica 560. */
export const POBLACIONES = { cdc: 'la que usa el CDC en su boletín', censo: 'la del censo del INEI' };
/** Donde hay pocos casos, dos más ya son un alza de 100 %: el mismo mínimo que pide la fila de salud (modelo1.js). */

const SEMANAL = { boletin: true }, ALTO = 'está en naranja o rojo';
const EN_AVISO = { certeza: 'aviso' };
const INVESTIGAN = 'Incluye las que todavía se investigan.', PROBABLES = 'Incluye los casos probables.', EN_5 = 'Solo cuenta a menores de 5 años: es la única edad que publica el CDC.';
const LEPTO = { por: 'departamento', habitantes: 'cdc', capa: 'leptospirosis', ...SEMANAL }, DIARREAS = { por: 'departamento', habitantes: 'censo', capa: 'diarreas', ...SEMANAL };
/** Lo que nombran los reportes de emergencia: un mínimo, que crece también porque se leen más reportes. Llega en la fila de impacto, y
 * cada uno va a su tema: los de huaicos no se cuentan con las lluvias. */
const COEN = { por: 'departamento', alMenos: true, algunos: 'Ahí no los nombra ningún reporte leído', ninguno: 'Ningún reporte leído los nombra', nota: 'Es un mínimo: cuenta los reportes de emergencia del COEN que se pudieron leer; una emergencia sin reporte no está. No se suma con el acumulado del INDECI.' };
const POR_LLUVIAS = { ...COEN, tema: 'inundacion', capa: 'lluvia' }, POR_HUAICOS = { ...COEN, tema: 'huaicos', capa: 'quebradas' };
/** El acumulado del INDECI, que nadie deja leer: lo que anota el equipo sale como un hecho suyo, no aquí. No se ofrecen, porque nunca tendrían un
 * dato; siguen descritas para quien ya eligió una. Las cifras que sí llegan son las del COEN. */
const A_MANO = { sinLector: true };
/** Las camas llegan en la fila de salud y son del tema sanitario. */
const CAMAS = { tema: 'sanitario', por: 'departamento', nota: 'Son hospitales del MINSA y de los gobiernos regionales; EsSalud y las clínicas no informan aquí.' };
const ALGUNOS = { algunos: 'Ahí ningún hospital informa estas camas' };
/** De una fila, el valor de una medida que no es el suyo: la fuente da las camas libres y, de denominador, todas. */
/** Más camas libres que camas, o una cantidad negativa, es un dato mal escrito: no da un porcentaje, ni mucho menos un verde. */
export const camasOcupadas = (libres, todas) => (Number.isFinite(libres) && todas > 0 && libres >= 0 && libres <= todas ? (1 - libres / todas) * 100 : null);
export const SACA = { ocupadas: (i) => camasOcupadas(i.valor, i.denominador) };
const OCUPACION = { tipo: 'porcentaje', saca: 'ocupadas', pide: 85 };
/** Un precio diario de Lima. Sus semanas se promedian. */
const PRECIO = { sitio: '15', tipo: 'precio', serie: 'promedio', anual: true };
export const MEDIDAS = [
  medida('salud', 'dengue-se', 'casos de dengue en una semana', { serie: true, anual: true, por: 'departamento', habitantes: 'cdc', ya: 'dengue', ...SEMANAL }),
  medida('salud', 'dengue-casos', 'casos de dengue en lo que va del año', { por: 'departamento', habitantes: 'cdc', ...SEMANAL }),
  medida('salud', 'dengue-hospital-se', 'hospitalizados por dengue en una semana', { serie: true, por: 'departamento', habitantes: 'cdc', ...SEMANAL }),
  medida('salud', 'dengue-muertes', 'muertes por dengue en el año', { nota: INVESTIGAN, por: 'departamento', habitantes: 'cdc', capa: 'muertes', ...SEMANAL }),
  medida('salud', 'dengue-muertes-confirmadas', 'muertes por dengue ya confirmadas en el año', { capa: 'muertes', parte: 'de las muertes por dengue del año', asi: 'ya está confirmada', ...SEMANAL }),
  medida('salud', 'dengue-incidencia', 'casos de dengue por 100 000 habitantes en el año', { tipo: 'tasa', ...SEMANAL }),
  medida('salud', 'leptospirosis-se', 'casos de leptospirosis en una semana', { serie: true, ...LEPTO, nota: PROBABLES, ya: 'leptospirosis' }),
  medida('salud', 'leptospirosis-casos', 'casos de leptospirosis en lo que va del año', { ...LEPTO, nota: PROBABLES }),
  medida('salud', 'leptospirosis-muertes', 'muertes por leptospirosis en el año', { ...LEPTO, nota: 'Incluye las probables.' }),
  medida('salud', 'leptospirosis-hospital-se', 'hospitalizados por leptospirosis en una semana', { serie: true, habitantes: 'cdc', capa: 'leptospirosis', ...SEMANAL }),
  medida('enfermedades', 'diarreas-se', 'episodios de diarrea en una semana', { serie: true, anual: true, ...DIARREAS, ya: 'diarreas' }),
  medida('enfermedades', 'diarreas-se-cambio', 'cambio de los episodios de diarrea en una semana', { capa: 'diarreas', tipo: 'porcentaje', signo: true, ...SEMANAL }),
  medida('enfermedades', 'diarreas-casos', 'episodios de diarrea en lo que va del año', DIARREAS),
  medida('enfermedades', 'diarreas-hospital', 'hospitalizados por diarrea en el año', SEMANAL),
  medida('enfermedades', 'diarreas-muertes', 'muertes por diarrea en el año', { nota: INVESTIGAN, ...SEMANAL }),
  medida('enfermedades', 'neumonias-se', 'episodios de neumonía en una semana', { serie: true, anual: true, ya: 'neumonias', ...SEMANAL }),
  medida('enfermedades', 'neumonias-casos', 'episodios de neumonía en lo que va del año', SEMANAL),
  medida('enfermedades', 'neumonias-hospital', 'hospitalizados por neumonía en el año', SEMANAL),
  medida('enfermedades', 'neumonias-muertes', 'muertes por neumonía en el año', SEMANAL),
  medida('enfermedades', 'neumonias-60-muertes', 'muertes por neumonía en personas de 60 o más en el año', SEMANAL),
  medida('enfermedades', 'respiratorias-se', 'infecciones respiratorias en menores de 5 en una semana', { serie: true, anual: true, nota: EN_5, ...SEMANAL }),
  medida('enfermedades', 'respiratorias-casos', 'infecciones respiratorias en menores de 5 en el año', { nota: EN_5, ...SEMANAL }),
  medida('enfermedades', 'respiratorias-razon', 'infecciones respiratorias por 10 000 menores de 5 en el año', { por: 'departamento', tipo: 'tasa', pide: 8000, capa: 'respiratorias', nota: EN_5, ...SEMANAL }),

  medida('salud', 'camas-ocupacion', 'camas de hospital ocupadas', { ...CAMAS, ...OCUPACION, familia: 'camas-disponibles', capa: 'camas' }),
  medida('salud', 'camas-disponibles', 'camas de hospital libres', { serie: 'promedio', anual: true, ...CAMAS, capa: 'camas', ya: 'camas' }),
  medida('salud', 'camas-uci-ocupacion', 'camas de cuidados intensivos ocupadas', { ...CAMAS, ...OCUPACION, ...ALGUNOS, familia: 'camas-uci-disponibles', capa: 'uci' }),
  medida('salud', 'camas-uci-disponibles', 'camas de cuidados intensivos libres', { serie: 'promedio', anual: true, ...CAMAS, ...ALGUNOS, mejora: true, capa: 'uci' }),
  medida('salud', 'camas-uviclin-ocupacion', 'camas solo para dengue ocupadas', { ...CAMAS, ...OCUPACION, ...ALGUNOS, familia: 'camas-uviclin-libres', capa: 'uviclin' }),
  medida('salud', 'camas-uviclin-libres', 'camas libres solo para dengue', { ...CAMAS, ...ALGUNOS, capa: 'uviclin', ya: 'uviclin' }),
  medida('salud', 'camas-dengue-ocupadas', 'camas ocupadas por dengue', { serie: 'promedio', ...CAMAS, habitantes: 'cdc', capa: 'uviclin', ya: 'camas-dengue' }),
  medida('salud', 'camas-dengue-uci', 'camas de cuidados intensivos ocupadas por dengue', { ...CAMAS, por: null, capa: 'uci', pronostico: 'promedio' }),

  medida('lluvia', 'lluvia-provincias', 'aviso de lluvia', { familia: 'aviso-lluvia', por: 'provincia', tipo: 'nivel', pais: false, ...EN_AVISO }),
  medida('lluvia', 'lluvia-departamentos', 'aviso de lluvia', { familia: 'aviso-lluvia', por: 'departamento', tipo: 'nivel', pais: false, ...EN_AVISO }),
  medida('lluvia', 'avisos-lluvia', 'avisos de lluvia vigentes', { nota: 'Una ampliación lleva otro número y cuenta como otro aviso.', ...EN_AVISO }),
  medida('lluvia', 'umbral-lluvia', 'estaciones que llegaron a su umbral de lluvia', { por: 'departamento', parte: 'de las estaciones de lluvia', asi: 'llegó a su umbral' }),
  medida('rios', 'rio-estaciones', 'el río en su umbral', { familia: 'rio-estacion', por: 'estacion', tipo: 'nivel', pais: false }),
  medida('rios', 'rio-umbral', 'estaciones de río sobre su umbral', { por: 'departamento', parte: 'de las estaciones de río', asi: 'está sobre su umbral' }),
  medida('rios', 'caudal-sullana', 'caudal del río Chira en Sullana, máximo en 24 horas, en m³/s', { familia: 'caudal-maximo', sitio: 'PECHP-SULLANA', unidad: 'm³/s', nota: 'Es el mayor de las 24 horas antes de las 07:00, del informe diario del Proyecto Especial Chira Piura: el río puede haber bajado o subido después.' }),
  medida('rios', 'inundado-ha', 'hectáreas inundadas en Piura, como mínimo', { sitio: '20', alMenos: true,
    nota: 'Es una señal parcial: lo que alcanza a ver el radar del satélite Sentinel-1 cada 6 días (Copernicus). No ve toda el agua: no puede ver dentro de las ciudades ni la altura del agua, y solo se mide en Piura: en los demás departamentos no se distingue de un mes seco.' }),

  medida('quebradas', 'quebradas-aviso', 'aviso de posible huaico', { familia: 'aviso-quebradas', por: 'distrito', tipo: 'nivel', pais: false, total: 'quebradas-distritos', ...EN_AVISO }),
  medida('quebradas', 'quebradas-distritos', 'distritos con aviso de posible huaico, de cualquier color', { por: 'departamento', ...EN_AVISO }),
  medida('quebradas', 'expuestos-ccpp', 'centros poblados en naranja o rojo por posible huaico', { parte: 'de los centros poblados en aviso de posible huaico', asi: ALTO, ...EN_AVISO }),
  medida('quebradas', 'expuestos-escuelas', 'servicios educativos en naranja o rojo por posible huaico', { parte: 'de los servicios educativos en aviso de posible huaico', asi: ALTO, ...EN_AVISO }),
  medida('quebradas', 'expuestos-salud', 'establecimientos de salud en naranja o rojo por posible huaico', { por: 'departamento', parte: 'de los establecimientos de salud en aviso de posible huaico', asi: ALTO, ...EN_AVISO }),
  medida('quebradas', 'expuestos-vias', 'km de vía nacional en naranja o rojo por posible huaico', { por: 'departamento', parte: 'de los km de vía nacional en aviso de posible huaico', asi: ALTO, ...EN_AVISO }),

  medida('agua', 'agua-cortes', 'cortes de agua en curso', { serie: 'promedio', anual: true, por: 'departamento', ya: 'agua' }),
  medida('agua', 'agua-imprevistos', 'cortes de agua imprevistos', { serie: 'promedio', anual: true, parte: 'de los cortes de agua en curso', asi: 'es imprevisto' }),
  medida('agua', 'cortes-anunciados', 'cortes de agua anunciados para los próximos 4 días', EN_AVISO),
  medida('agua', 'embalses', 'agua almacenada', { familia: 'embalse', por: 'embalse', ambito: 'punto', tipo: 'porcentaje', pais: false }),
  medida('luz', 'luz-cortes', 'cortes de luz en 24 horas', { por: 'departamento', ya: 'luz' }),
  medida('transporte', 'vias', 'tramos de vía nacional cerrados', { por: 'departamento', ya: 'transporte', parte: 'de los tramos de vía nacional afectados', asi: 'está cerrado', pronostico: 'promedio' }),
  medida('transporte', 'vias-crecida', 'km de vía nacional con crecida prevista en rojo', { por: 'departamento', certeza: 'modelo' }),
  medida('combustible', 'combustible', 'emergencias abiertas de suministro de combustible o gas'),
  medida('alimentos', 'mercado-total', 'toneladas de alimentos que entraron al mercado mayorista de Lima', { sitio: '15' }),
  medida('alimentos', 'mercado-total-cambio', 'ingreso de alimentos al mercado mayorista de Lima frente a las cuatro semanas anteriores', { sitio: '15', tipo: 'porcentaje', signo: true }),
  medida('alimentos', 'precio-papa', 'precio de la papa al por mayor en Lima, en soles por kilo', PRECIO),
  ...[['cebolla', 'la cebolla'], ['limon', 'el limón'], ['tomate', 'el tomate'], ['zanahoria', 'la zanahoria'], ['pollo', 'el pollo vivo']].map(([id, dice]) => medida('alimentos', `precio-${id}`, `precio ${dice.startsWith('el ') ? `d${dice}` : `de ${dice}`} al por mayor en Lima, en soles por kilo`, PRECIO)),
  medida('alimentos', 'ayuda-alimentos', 'lugares con alimentos para los afectados, entregados o anunciados en 30 días', { junta: ['lugar distinto', 'lugares distintos'], nota: 'Es una señal parcial: los lugares que nombran las notas del PAE, el INDECI y el MIDIS. Dice a dónde va la ayuda y no dónde falta comida: un lugar que no figura puede necesitarla igual.' }),
  medida('social', 'protestas', 'notas de la Defensoría sobre protestas en 7 días'),
  medida('alimentos', 'precios-anual', 'alza de precios en un año', { por: 'ciudad', ambito: 'provincia', tipo: 'porcentaje', signo: true, ...SEMANAL }),
  medida('social', 'conflictos-activos', 'conflictos sociales activos', { por: 'departamento', parte: 'de los conflictos sociales', asi: 'está activo', ...SEMANAL }),
  medida('social', 'conflictos', 'conflictos sociales, activos y latentes', { por: 'departamento', ...SEMANAL }),

  medida('medicinas', 'medicinas', 'lugares con falta de medicinas, según la Contraloría, en 30 días', { ya: 'medicinas', junta: ['lugar distinto', 'lugares distintos'] }),

  medida('impacto', 'fallecidos-lluvias', 'fallecidos por lluvias, como mínimo', POR_LLUVIAS),
  medida('impacto', 'desaparecidos-lluvias', 'desaparecidos por lluvias, como mínimo', POR_LLUVIAS),
  medida('impacto', 'viviendas-destruidas-lluvias', 'viviendas destruidas por lluvias, como mínimo', POR_LLUVIAS),
  medida('impacto', 'heridos-lluvias', 'heridos por lluvias, como mínimo', POR_LLUVIAS),
  medida('impacto', 'damnificados-lluvias', 'damnificados por lluvias, como mínimo', POR_LLUVIAS),
  medida('impacto', 'afectados-lluvias', 'afectados por lluvias, como mínimo', POR_LLUVIAS),
  medida('impacto', 'fallecidos-huaicos', 'fallecidos por huaicos y deslizamientos, como mínimo', POR_HUAICOS),
  medida('impacto', 'desaparecidos-huaicos', 'desaparecidos por huaicos y deslizamientos, como mínimo', POR_HUAICOS),
  medida('impacto', 'viviendas-destruidas-huaicos', 'viviendas destruidas por huaicos y deslizamientos, como mínimo', POR_HUAICOS),
  medida('impacto', 'heridos-huaicos', 'heridos por huaicos y deslizamientos, como mínimo', POR_HUAICOS),
  medida('impacto', 'damnificados-huaicos', 'damnificados por huaicos y deslizamientos, como mínimo', POR_HUAICOS),
  medida('impacto', 'afectados-huaicos', 'afectados por huaicos y deslizamientos, como mínimo', POR_HUAICOS),

  medida('impacto', 'impacto-fallecidos', 'fallecidos por las lluvias', A_MANO),
  medida('impacto', 'impacto-desaparecidos', 'desaparecidos por las lluvias', A_MANO),
  medida('impacto', 'impacto-heridos', 'heridos por las lluvias', A_MANO),
  medida('impacto', 'impacto-damnificados', 'damnificados por las lluvias', A_MANO),
  medida('impacto', 'impacto-afectados', 'afectados por las lluvias', A_MANO),
];

/** Cuántas emergencias hubo: tiene su número en la tarjeta, y no se elige ni tiene umbral propio todavía. */
const DE_LA_TARJETA = [
  medida('impacto', 'emergencias-lluvias', 'emergencias por lluvias o inundaciones, como mínimo', POR_LLUVIAS),
  medida('impacto', 'emergencias-huaicos', 'huaicos y deslizamientos, como mínimo', POR_HUAICOS),
];
const POR_ID = new Map([...MEDIDAS, ...DE_LA_TARJETA].map((m) => [m.id, m]));
export const medidaDe = (id) => POR_ID.get(id) || null;
/** Las que se pueden ofrecer en un tema: las que alguna fuente llena y no tienen su propia ventana. */
export const medidasDe = (tema) => MEDIDAS.filter((m) => m.tema === tema && !m.sinLector && !CON_VENTANA.has(m.fila));
