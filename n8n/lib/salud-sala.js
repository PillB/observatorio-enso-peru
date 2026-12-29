// La sala situacional diaria del CDC es una aplicación Shiny: no hay un archivo que bajar, sino una sesión a la que se le piden
// tablas. Se habla su canal por HTTP (SockJS, «xhr»), el mismo que usan su página y python/enso/tablero/den_sala.py.
const SALA = 'https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/';
const TABLAS = ['tbl_dep', 'tbl_dis', 'tbl_edad_sexo', 'tbl_casos_sem', 'tbl_hosp_sem', 'tbl_def_sem'];
const TITULOS = { tbl_dep: 'tit_tbl_dep', tbl_dis: 'tit_tbl_dis', tbl_edad_sexo: 'tit_tbl_etapa', tbl_casos_sem: 'tit_casos_sem', tbl_hosp_sem: 'tit_hosp_sem', tbl_def_sem: 'tit_def_sem' };
const SALIDAS = [...TABLAS, ...Object.values(TITULOS)];
const CLIENTE = { pixelratio: 1, url_protocol: 'https:', url_hostname: 'app7.dge.gob.pe', url_port: '', url_pathname: '/maps2/shiny_sala_diaria_web/', url_hash_initial: '', url_hash: '', singletons: '' };
const plano = (t) => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f*]/g, '').replace(/\s+/g, ' ').trim().toUpperCase();

/** «Corte diario: 28-12-2026» → 2026-12-28. */
function corteDe(html) {
  const m = /Corte diario:\s*(\d{2})-(\d{2})-(\d{4})/.exec(html);
  if (!m) throw new Error('la página ya no dice su corte diario');
  return `${m[3]}-${m[2]}-${m[1]}`;
}

function inicio(enfermedad) {
  return {
    'tab-tend_modo': 'SEMANAL', 'tab-edad_tipo': 'CASOS', 'tab-sel_enf': enfermedad.toUpperCase(), 'tab-tabs_main': 'Matrices semanales', 'tab-pills_tendencias': 'Tendencia general',
    'tab-pills_indicadores': 'pill_dep', 'tab-pills_matrices': 'casos_sem', 'tab-run:shiny.action': 0, 'tab-sel_dep': 'TODOS', 'tab-sel_prov': 'TODAS', 'tab-sel_dist': 'TODOS',
    'tab-sel_diresa': 'LIMA REGIÓN', 'tab-sel_ambito': 'DEP', ...Object.fromEntries(SALIDAS.map((s) => [`.clientdata_output_tab-${s}_hidden`, false])),
    ...Object.fromEntries(Object.entries(CLIENTE).map(([k, v]) => [`.clientdata_${k}`, v])), '.clientdata_url_search': `?enf=${enfermedad}`,
  };
}

/** Los mensajes de una respuesta del canal: «h» es un latido; «a[…]», una lista; lo demás, el cierre. */
function mensajes(cuerpo) {
  if (cuerpo.startsWith('h')) return [];
  if (!cuerpo.startsWith('a')) throw new Error(`la sala cerró la sesión: ${cuerpo.slice(0, 80)}`);
  return JSON.parse(cuerpo.slice(1)).map((t) => {
    const i = t.indexOf('|m|');
    if (i < 0) throw new Error(`la sala cerró la sesión: ${t.slice(0, 80)}`);
    return JSON.parse(t.slice(i + 3));
  });
}

/** Donde no hay a quién contar, la sala no manda la tabla: manda un error que lo dice. Otro error no es un cero. */
function valoresDe(mensaje) {
  const salen = Object.entries(mensaje.values ?? {});
  for (const [k, e] of Object.entries(mensaje.errors ?? {})) if (/^No se presentan/.test(String(e?.message))) salen.push([k, null]);
  return salen.map(([k, v]) => [k.replace(/^tab-/, ''), v]);
}

/** El título prueba de qué lugar, enfermedad y año es la tabla: la de un pedido anterior puede llegar tarde. */
function comprobarTitulo(titulo, { enfermedad, lugar, anio, empieza = '' }) {
  const t = plano(titulo);
  if (!t.startsWith(plano(empieza)) || !t.includes(` DE ${plano(enfermedad)} `) || !t.endsWith(` - ${plano(lugar)}, ${anio}`)) throw new Error(`la sala devolvió «${String(titulo).slice(0, 100)}» y se pidió ${lugar}, ${anio}`);
}
/** El año epidemiológico lo dice el título. En enero la sala puede seguir unos días con el anterior. */
function anioDe(titulo, corte) {
  const anio = /, (\d{4})\*?\s*$/.exec(titulo)?.[1];
  const [a, mes] = corte.split('-');
  if (anio !== a && !(mes === '01' && Number(anio) === Number(a) - 1)) throw new Error(`la sala muestra el año ${anio} con corte ${corte}`);
  return anio;
}
const datosDe = (v) => {
  const d = v?.x?.tag?.attribs?.data;
  if (v && !d) throw new Error('una tabla de la sala cambió de forma');
  return d ?? null;
};

/** ``pedir(url, cuerpo)`` hace un POST y devuelve {estado, texto}. */
function nuevaSesion(pedir, { enfermedad, corte, reloj = Date.now, azar = Math.random }) {
  const base = `${SALA}__sockjs__/${String(Math.floor(azar() * 1000)).padStart(3, '0')}/${Math.floor(azar() * 2 ** 40).toString(36).padStart(8, '0')}`;
  const TIPOS = { CASOS: 'Casos', HOSP: 'Hospitalizados', DEF: 'Defunciones' };
  let clics = 0;
  let anio;
  async function post(ruta, cuerpo = '') {
    const r = await pedir(base + ruta, cuerpo);
    if (![200, 204].includes(r.estado)) throw new Error(`la sala respondió HTTP ${r.estado}`);
    return r.texto;
  }
  const manda = (method, data) => post('/xhr_send', JSON.stringify([`0|m|${JSON.stringify({ method, data })}`]));
  async function espera(salidas, segundos) {
    const vistos = {};
    for (const fin = reloj() + segundos * 1000; reloj() < fin;) {
      for (const m of mensajes(await post('/xhr'))) Object.assign(vistos, Object.fromEntries(valoresDe(m)));
      if (salidas.every((s) => s in vistos)) return vistos;
    }
    throw new Error(`la sala no terminó de responder en ${segundos} s`);
  }
  function revisar(vistos, lugar, tipo) {
    for (const [tabla, titulo] of Object.entries(TITULOS)) comprobarTitulo(vistos[titulo], { enfermedad, lugar, anio, empieza: tabla === 'tbl_edad_sexo' ? TIPOS[tipo] : '' });
    return Object.fromEntries(TABLAS.map((t) => [t, datosDe(vistos[t])]));
  }
  return {
    async abrir() {
      await post('/xhr');
      await post('/xhr_send', JSON.stringify(['0|o|']));
      await manda('init', inicio(enfermedad));
      const vistos = await espera(SALIDAS, 60);
      anio = anioDe(vistos.tit_casos_sem, corte);
      return { anio, ...revisar(vistos, 'Perú', 'CASOS') };
    },
    /** Todas las tablas de un departamento o de una provincia, con edad y sexo de los casos. */
    async lugar(departamento, provincia) {
      clics += 1;
      // La lista de provincias depende del departamento: por eso la provincia va después, como en la página.
      await manda('update', provincia ? { 'tab-sel_prov': provincia, 'tab-edad_tipo': 'CASOS' } : { 'tab-sel_dep': departamento, 'tab-sel_prov': 'TODAS', 'tab-sel_dist': 'TODOS', 'tab-edad_tipo': 'CASOS' });
      await manda('update', { 'tab-run:shiny.action': clics });
      for (let i = 0; ; i += 1) {
        const vistos = await espera(SALIDAS, 45);
        // Cambiar el tipo puede contestar antes que el botón: si es del lugar anterior, se espera la siguiente.
        try { return revisar(vistos, [departamento, provincia].filter(Boolean).join(' - '), 'CASOS'); } catch (e) { if (i) throw e; }
      }
    },
    async edad(lugar, tipo) {
      await manda('update', { 'tab-edad_tipo': tipo });
      const v = await espera(['tbl_edad_sexo', 'tit_tbl_etapa'], 45);
      comprobarTitulo(v.tit_tbl_etapa, { enfermedad, lugar, anio, empieza: TIPOS[tipo] });
      return datosDe(v.tbl_edad_sexo);
    },
  };
}

// @export
if (typeof module !== 'undefined') module.exports = { SALA, corteDe, mensajes, valoresDe, comprobarTitulo, anioDe, nuevaSesion };
