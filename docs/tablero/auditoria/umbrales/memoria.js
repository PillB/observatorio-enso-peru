/* Lo guardado en este navegador, sin que una pestaña borre lo de otra. Es una unión de tres vías por ficha: lo que esta pestaña no tocó desde la última vez
   que leyó o escribió se toma de lo guardado; lo que tocó, queda como ella lo dejó, también si lo quitó.
   Un borrador escrito aquí («mios») no lo reemplaza ni lo quita otra pestaña: se dejaría de ver lo que la persona está escribiendo. */
window.UnionTresVias = (function () {
  const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const elige = { // si las dos cambiaron el mismo corte guardado, vale el último que se guardó; un borrador es de quien lo escribe
    guard: (mio, suyo) => (suyo && (!mio || (suyo.guardado || '') > (mio.guardado || '')) ? suyo : mio),
    borr: (mio) => mio,
    base: (mio) => mio,
  };
  function queda(parte, escribo, antes, mio, suyo) {
    if (!escribo && igual(mio, antes)) return suyo;
    return igual(suyo, antes) ? mio : elige[parte](mio, suyo);
  }
  function una(parte, mios, antes = {}, mio = {}, suyo = {}) {
    const escribo = (id) => parte !== 'guard' && mios.has(id) && mio[id] !== undefined;
    const ids = [...new Set([...Object.keys(mio), ...Object.keys(suyo)])].sort();
    return Object.fromEntries(ids.map((id) => [id, queda(parte, escribo(id), antes[id], mio[id], suyo[id])]).filter(([, x]) => x !== undefined));
  }
  /** Los borradores escritos en esta pestaña, después de lo que acaba de cambiar. */
  const escritos = (mios, antes = {}, mio = {}) => new Set([...mios, ...Object.keys(mio).filter((id) => !igual(mio[id], antes[id]))].filter((id) => mio[id] !== undefined));
  return (antes, mio, suyo, mios = new Set()) => {
    const van = escritos(mios, antes.borr, mio.borr);
    return { mios: van, ...Object.fromEntries(['borr', 'guard', 'base'].map((p) => [p, una(p, van, antes[p], mio[p], suyo[p])])) };
  };
}());
