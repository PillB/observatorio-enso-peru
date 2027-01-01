// Los datos con los que se dibuja. El anfitrión los pone una vez, antes de cargar los visores: cada módulo los lee al empezar.
let puestos = null;

/** `dia`: el día en que se mira (AAAA-MM-DD). Sin él, el de hoy. */
export const pon = (datos, geografia, dia = null) => { puestos = { datos, geografia, dia }; };

export const lee = (que) => {
  if (!puestos) throw new Error('Los visores se cargaron antes que sus datos');
  return puestos[que];
};
