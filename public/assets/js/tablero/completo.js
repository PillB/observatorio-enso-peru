// ``tablero-externo/2`` es el mismo documento sin los campos vacíos, que ocupaban la séptima parte. Aquí vuelven, antes de que nadie lo lea: para el resto
// de la pantalla un campo que no vino es ``null``, «no se sabe», y nunca un cero ni una zona en calma. ``valor`` siempre viene escrito.
export const CORTO = 'tablero-externo/2';
const VACIOS = { denominador: null, nivel: null, motivo: null, anterior: null, enlace: null };
export const completo = (doc) => (doc.schema === CORTO ? { ...doc, indicadores: doc.indicadores.map((i) => ({ ...VACIOS, ...i })) } : doc);
