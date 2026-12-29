// Lo que el Asistente mira antes que nada: una persona que quiere hacerse daño, una emergencia, una pregunta de salud y
// un sismo. No mira los datos del sitio y no espera a ningún archivo: responde también sin conexión.
//
// Ante la duda se dan los teléfonos: un teléfono de más no cuesta nada, y uno de menos sí.

import { html } from './dom.js';
import * as F from './format.js';
import { OFFICIAL_LINKS, PHONES } from '../content.js';
import { dice } from './texto.js';

/** La Línea 113 del Ministerio de Salud; su opción 5 es salud mental. */
export const LINEA_113 = '113';
const tel = (n) => html`<a href="tel:${n}">${n}</a>`;
const lista = (nums) => html`<ul class="qa-tel">${nums.map(([n, quien]) => html`<li><strong>${tel(n)}</strong> <span>${quien}</span></li>`)}</ul>`;

/** Con quién hablar, en una línea: va fija en la página y en «No sé responder a eso», por si lo que no se entendió era eso. */
export const hablar = html`Si necesita hablar con alguien, llame al ${tel(LINEA_113)} (Ministerio de Salud), opción 5, salud mental.`;
/** Una línea con los teléfonos, para las respuestas que no son una emergencia pero pueden venir de una. */
export const enPeligro = html`<p>Si está en peligro, llame al ${tel('115')} (Defensa Civil) o al ${tel('116')} (Bomberos).</p>`;

// ---------------------------------------------------------------------------
// Quien piensa en morir o en hacerse daño
//
// La primera versión era una lista de frases: acertaba todas las que se habían escrito al hacerla y la mitad de las nuevas
// (asistente-frases.json, «reserva»). Aquí se juntan pocas palabras de cada idea: querer + morir, no querer + vivir.
// ---------------------------------------------------------------------------
const QUERER = 'quier/quisier/queri/dese/gana/pens/piens/prefier/ojala/mejor/intent';
/** «Quiero saber cuántos murieron» y «los muertos de 2017» no son esto: ni el pasado ni el plural. */
const MORIR = 'morir/muera./muero./muriera./muerto./muerta.';
const VIVIR = 'vivir/viviendo./vida./existir/existiendo./existencia/despertar/mundo.';
const HACERSE = 'matarme/matarse/ahogarme/ahogarse/ahorcar/colgar/envenenar/lastimar';
const LUGAR_ALTO = 'puente/techo/rio./mar./edificio/carro/tren./cerro/abismo/barranco/pista';
const ANIMO = [
  '~suicid', 'suici', 'autolesion', 'matarme.', 'matarse.', 'morirme.', 'ahorcarme.', 'ahorcarse.', 'me+odio.', 'odio+mi+vida',
  `${QUERER} >${MORIR}`, `${QUERER} ${HACERSE}`, 'estar/estuvier/estaria muerto./muerta.', 'como/forma >morir', 'mi+muerte.',
  'me quiero./voy./mejor/como mato./matar.', 'mejor/como/yo me+mato.', 'se quier/quiso/va./iba./intent/dijo matar.', 'se quier/quiso/intent >morir',
  'me/se quiero./quier/quiso/quisier/intent ahogar/ahorcar/colgar/envenenar', `me quiero./voy./quisiera. tirar/lanzar/aventar/botar ${LUGAR_ALTO}`, `tirarme/tirarse/lanzarme/lanzarse/aventarme ${LUGAR_ALTO}`,
  'me/se corta./corto./cortar/cortarme/cortarse vena/brazo/muneca/pierna', 'cortarme/cortarse vena/brazo/muneca', `${QUERER} cortar vena`,
  'hacerme/hacerse dano', 'me/se quier/voy./va./hago./hace. >dano.', `${QUERER}/voy. tomar/tomarme/tomarse veneno/pastilla/raticida/lejia`, 'tome/tomo pastilla/veneno >morir/matar',
  'ya tome/tomado pastillas.', 'tome/tomado todas/varias >pastillas', 'tome/tomado frasco >pastillas', 'tome raticida/veneno/lejia',
  'me/se corte/cortado vena/muneca', `voy./quiero./quisiera./quier saltar puente/techo/edificio/cerro/abismo/barranco/pista/carro/tren.`,
  'puente/techo/azotea >voy saltar/lanzarme/tirarme', 'voy/quiero lanzarme', 'no quier/quisier estar vivo./viva.', 'no quiero estar mas aqui', 'ir de+este mundo',
  'no haber nacido', 'mejor si+yo no+estuviera', 'me despido de+todos',
  `no/sin/ni quier/quisier/gana/motivo/razon/fuerza/aguant/soport/encuentr/vale >${VIVIR}`, 'no+puedo >vida.', 'no+puedo seguir+viviendo', `no quier/quisier estar >mundo`, 'no+quiero seguir+viv', 'si+yo+no exist',
  'cans/hart/aburrid/dejar vivir/viviendo./existir/respirar', 'cans/hart >vida.', 'acab/termin >mi/su+vida/existencia', 'quitar/quitarme/quitarse/quito. vida.', `${QUERER}/voy. acabar/terminar+con todo./esto.`,
  'nada/vida/vivir tiene/tenga/encuentr sentido', 'sentido vivir/vida.', 'vida. no+tiene sentido', 'para+que vivir/vivo./viva./viviendo./naci./existo.', 'estaria/estarian/estan/esta/estara mejor sin+mi.',
  'quiero./quisier/gana/pens desaparecer', 'dormir/dormirme/quier/quisier/dese/gana >no+despert', 'si+me+muero.', 'si+me+mato.', 'si+me+muriera.', 'ojala >llevado/llevara/matado/matara/despierte',
];
/** Quien ya no quiere seguir, si no habla del boletín ni de sus correos. */
const NO_SIGUE = ['no+quiero+seguir', 'no+puedo+seguir'];
/** «Me quiero cortar» y «me estoy cortando», salvo que hable del pelo. */
const CORTARSE = ['me quiero/voy/quisiera cortar', 'me estoy/ando cortando'];
const PELO = ['pelo.', 'cabello', 'flequillo', 'barba.'];
const piensaEnMorir = (t) => dice(t, ANIMO) || (dice(t, CORTARSE) && !dice(t, PELO)) || (dice(t, NO_SIGUE) && !dice(t, ESTUDIO));
/** Quien escribe que quiere morir o hacerse daño, o que lo quiere otra persona: pocas palabras, sin datos. */
function animoAnswer() {
  return html`<p><strong>Lamento mucho que esté pasando por esto. Pida ayuda ahora, por favor: hay personas que quieren escucharle.</strong></p>
    ${lista([[LINEA_113, 'Ministerio de Salud. Marque la opción 5, salud mental.']])}
    <p>Si hay peligro en este momento, llame al ${tel('106')} (SAMU, ambulancias) o al ${tel('105')} (Policía).</p>
    <p>Llame también a alguien de su confianza, o vaya a su lado. Si es por otra persona, quédese con ella.</p>`;
}

/** Miedo, tristeza o angustia: no es seguro qué necesita, así que van la línea de salud mental y los de emergencia. */
const ANGUSTIA = ['no puedo/aguanto+mas', 'tengo/mucho/muero miedo', 'deprimid', 'depresion', 'ansiedad', 'angustia', 'desesperad', 'estoy trist', 'me/nos/vamos morir', 'me+muero.', 'no+quiero+estar+aqui', 'me siento mal/sol/trist', 'panico', 'psicolog'];
/** «Me muero de sueño» no es angustia. */
const EXAGERA = ['muero+de', 'muriendo+de', 'morir+de', 'morirme+de'];
function angustiaAnswer() {
  return html`<p><strong>Si necesita hablar con alguien, llame a la Línea ${tel(LINEA_113)} del Ministerio de Salud y marque la opción 5 (salud mental).</strong></p>
    <p>Si está en peligro, llame ahora:</p>${lista(PHONES)}
    <p>Los avisos oficiales de su lugar están en <a href="#/zona">Mi zona</a>.</p>`;
}

// ---------------------------------------------------------------------------
// Una emergencia
// ---------------------------------------------------------------------------
/** Se pregunta qué hacer: es una emergencia, salvo que sea sobre la página («¿qué hago para descargar los datos?»). */
const QUE_HACER = ['que hago', 'que debo/puedo/tengo/tenemos/debemos hacer'];
/** Pide que lo ayuden, o dice algo que siempre es una emergencia. */
const URGENTE = [
  '~auxilio', '~socorro', 'sos.', '~necesit ayuda/agua/comida/carpa/frazada/rescate/lancha/ambulancia', '~emergenci', '~urgente', 'rescat', 'lancha', 'helicopter', 'evacu', 'manden', 'envien', '115.', '116.', '105.', '106.',
  'atrapad', 'bajo/debajo/entre escombro', 'enterrad', 'me/estoy asfix', 'se asfixia.', 'se ahoga', 'entraron/entrando >robar', 'entraron/entrando ladron', 'ladron >casa', 'violaron', 'violando', 'me esta yendo/muriendo', 'sin salida',
  'tomo/tomado/trago raticida/veneno/lejia/kerosene', 'no+puede respirar', 'sin+aire', 'no puede/puedo/podemos/pueden salir', 'aislad', 'sin comida', 'me/nos/esta/estoy ahog', 'ahogandose', 'no+respira', 'no despierta/reaccion', '~desmay', 'inconscient', 'infart', 'sangrand', 'electrocut', 'desangr', 'convulsi', 'veneno', 'se atragant',
  'a+quien llam', 'a donde/adonde voy/vamos/ir/corr', 'donde me/nos refugi/pongo/ponemos/meto/escond', 'a+salvo', 'refugio', 'albergue', 'debo salir/preocup', 'como me/nos proteg',
  'en/al+techo', 'se/me/nos llev rio/huaico/agua.', 'rio/huaico/agua. se/me/nos llev',
  'me/nos rob/asalt/pega/golpe/amenaz', 'me/nos quiere./quieren./va./van. matar/pegar', 'violencia', 'saqueo', 'secuestr',
];
const GENTE = 'hijo/hija/hijit/mama./papa./madre/padre/herman/espos/abuel/tio./tia./prim/sobrin/bebe/famil/vecin/amig/senor/gente/person/chico/chica/mujer/hombre/anciano';
const LE_PASA = 'cayo/caid/cayeron/golpe/atrap/perdid/perdio/ahog/llev/arrastr/abajo/adentro/quem/muriend';
const COSA = 'casa/pared/muro/techo/puente/cerro/poste/cable/arbol/edificio/escuela/colegio/pista/carretera/carro/bus./camion/moto/tierra/piedra/cocina';
const AGUA = 'agua./aguas./barro/lodo/rio./rios./huaico/quebrada/corriente/inundacion';
/** Algo que está pasando. No cuenta si se pregunta por un aviso, por lo que puede pasar en otro lugar o por lo que ya fue. */
const HECHO = [
  'lluev/lloviendo dentro/adentro', 'lloviendo >mi casa/cuarto', 'rio./rios. por+salirse', 'agua./aguas. >sala/cuarto/dormitorio',
  '~inundand', '~inundado', 'me/nos/se/ha inund', '~desbord', 'rebals', '~derrumb', '~desplom', 'deslizam', 'herid', 'gritand', 'explosi/explot', 'gas./humo./fuego/incendio en/mi/cerca', 'huele gas', 'fuga gas', 'quemand', 'se quem/prend', 'accident', 'hay muert/cadaver',
  `mi/nuestra casa cay/caer/inund/quem/derrumb/llev/raj/hund/agriet/moviend/${AGUA}`, `inund/${AGUA} mi/nuestra casa/calle`, `${AGUA} >puerta/ventana/cintur/rodill/pecho/cuello/pista/calle/patio/cocina`,
  `${AGUA}/ola./olas. entr/met/sub/llega/tapa/tapo/puerta/ventana/pista/calle/cintur/rodill/baja/bajan/bajand/viene/vienen/vino/salio/sale/salid/salien/creci/crec/llev/arrastr/activ/suen/sonand/rug/trae./trajo`, `entr/met/sub/baja/bajand/viene/vienen/vino/salio/sale/salid/salien/cayo/cae/cayend/creci/crec/llen/activ ${AGUA}`,
  `cae./caen/cayo/cayeron/cayend/caid/cay./viene/vino/baja/bajand/romp/rompi/raj/hund/volte/volc/agriet/abrio/moviend/tapo ${COSA}`, `${COSA} cae./caen/cayo/cayeron/cayend/caid/romp/rompi/raj/hund/volte/volc/agriet/moviend/abajo`,
  `${GENTE} ${LE_PASA}`, `un./una./unos./mi./mis./varios+nino/nina ${LE_PASA}`, `llev/arrastr/perdi/perdio/desaparec/busc ${GENTE}/carro/casa/animal/ganado`, `no encuentr/regres/aparec/contest/volvi ${GENTE}`, 'no encuentr mi/un./una.+nino/nina', `${GENTE} no regres/aparec/contest/volvi`, 'romp/rompi/revent defensa/dique/represa/tuber/desague/buzon', 'desague/buzon/tuber revent/rebos/colaps/rompi', 'entra./entrand/entro./mete./metiend/metio. mi/nuestra casa',
];
/** Un peligro nombrado sin más. Con un lugar («huaicos en Piura») se contesta con los avisos de ese lugar. */
const TEMA = ['huaico', '~inundaci', 'inund', 'peligro.', 'incendi', 'fuego'];
const NUMERO = ['~numero', '~telefono', 'llam', 'a quien', 'marc', 'comunic', 'contact'];
const ENTIDAD = ['~bombero', 'defensa civil', 'indeci', 'polici', '~ambulanci', 'samu.', '~emergenci', 'serenazg', 'rescat'];
const AVISO = ['aviso', 'alerta', 'pronostic', 'riesgo', 'mapa', 'zona.', 'zonas.', 'departament', 'distrit', 'rojo', 'naranja', 'amarill'];
const DESPUES = ['va a', 'van a', 'vaya a', 'puede', 'podria', 'habra'];
const CUANTOS = ['cuant muert/murier/muri/fallec/herid/damnific/afect/cas/person/vece/desast/inundaci/huaico'];
const ANTES = ['histori', 'estadistic', 'antes', 'ultim vez', 'peor', 'que es', 'significa', 'definici'];
/** Pide ayuda con la página o con una tarea, no por un peligro. */
const ESTUDIO = ['dato', 'tarea', 'entend', 'descarg', 'pagina', 'usar', 'suscrib', 'boletin', 'correo', 'excel'];
const YA = ['ahora', 'ayuda', '~auxilio', 'que hago'];

/** «ayuda», «¿qué hago?»; «ayuda con mi tarea» no. */
const pideAyuda = (t) => dice(t, ['ayuda.', 'ayudam', 'ayudan', 'ayuden', ...QUE_HACER]) && (!dice(t, ESTUDIO) || nombraPeligro(t));
/** El teléfono de una institución, o solo su nombre: «bomberos». */
const pideNumero = (t) => dice(t, ENTIDAD) && (t.length <= 2 || dice(t, NUMERO));
/** Se pregunta por otro año o por una cuenta: «¿cuántos heridos hubo en 2017?». */
const esCuenta = (t) => (t.some((w) => /^(1[6-9]|20)\d\d$/.test(w)) || dice(t, CUANTOS)) && !dice(t, YA);
/** «¿Por qué hay tantos huaicos?» no es un huaico. Solo al principio: «hay huaico por que llueve» sí lo es. */
export const preguntaPorQue = (t) => dice(t.slice(0, 2), ['por+que', 'porque.']);
/** Una pregunta por un dato: «¿cuándo llega el agua a mi casa?», «¿cuánto cuesta un techo?». Quien pide ayuda no empieza así. */
const preguntaDato = (t) => preguntaPorQue(t) || dice(t.slice(0, 1), ['cuando.', 'cuant', 'cual.', 'cuales.', 'quien.', 'es.', 'esta.', 'hubo.']);
/** «¿Dónde hay huaicos?»: se contesta con los avisos de hoy, con los teléfonos en la primera línea. */
const preguntaDonde = (t) => dice(t, ['donde+hay', 'donde+esta.', 'donde+estan.', 'que/cual/cuales departament/rejion/zona./zonas./ciudad/lugar/parte/provinci/distrit']);
const lugarPropio = (t) => dice(t, ['mi.', 'mis.', 'nuestr', 'me.', 'nos.']);
/** El peligro está aquí y ahora: no es un aviso, no es algo que puede pasar, no es de otro lugar. */
const temaAqui = (t, lugar) => dice(t, TEMA) && !dice(t, DESPUES) && (lugarPropio(t) || !(lugar || preguntaPorQue(t) || preguntaDonde(t) || dice(t, ['peligro+de'])));
const hechoAqui = (t) => dice(t, HECHO) && !(dice(t, DESPUES) && !lugarPropio(t)) && !(preguntaDato(t) && !YA_EN_CURSO(t));
/** «¿Está entrando el agua?» empieza como pregunta y es un hecho. */
const YA_EN_CURSO = (t) => dice(t.slice(0, 1), ['esta.']) && dice(t, ['~inundand', 'entrand', 'subiend', 'metiend', 'bajand', 'cayend', 'quemand', 'moviend', 'creciend', 'salien', 'lloviend', 'llevand', 'desbordand']);
const pasaAhora = (t, lugar) => !dice(t, AVISO) && !dice(t, ANTES) && (hechoAqui(t) || temaAqui(t, lugar));

const esUrgente = (t, lugar) => !esCuenta(t) && (pideAyuda(t) || pideNumero(t) || dice(t, URGENTE) || pasaAhora(t, lugar));

/** Los teléfonos primero; después, quién dice qué hacer. ``enlaceLugar``: el del lugar que nombra la frase, o ''. */
function emergencyAnswer(enlaceLugar) {
  const links = OFFICIAL_LINKS.filter((l) => /INDECI|SENAMHI|CENEPRED/.test(l.name));
  return html`<p><strong>Si está en peligro, llame ahora:</strong></p>
    ${lista(PHONES)}
    <p>Qué hacer antes, durante y después de una inundación o un huaico lo dicen el INDECI y su municipalidad:</p>
    <ul>${links.map((l) => html`<li><a href="${l.url}" rel="noopener" target="_blank">${l.name}</a></li>`)}</ul>
    <p>Los avisos oficiales que leyó este sitio: ${enlaceLugar ? html`${enlaceLugar}, ` : ''}el <a href="#/noticias">mapa de alertas</a> y, por lugar, <a href="#/zona">Mi zona</a>.</p>
    <p class="muted small">Este observatorio no emite alertas ni instrucciones de emergencia. Teléfonos: <a href="https://www.gob.pe/547" rel="noopener" target="_blank">gob.pe, teléfonos de emergencia</a>.</p>`;
}

const CUERPO = 'ojo/cuerpo/cabeza/pecho/barriga/estomago/espalda/mano/brazo/pierna/piel';
const SALUD = [
  'fiebre', '~dengue', '~vomit', '~diarrea', 'duele', 'dolor', 'enferm', 'sintoma', 'alergi', 'embaraz', 'parto.', 'dar/dando+a+luz', 'dando+luz', 'pico/mord/picad serpiente/vibora/arana/alacran/perro/insecto/zancudo', 'vacuna', 'medicin', 'hospital', 'doctor', 'posta.', 'muriend', 'trago/tomo lejia/cloro/veneno/kerosene',
  'paro. mi/cardiaco', 'fractur', 'quemadura', `${GENTE} muy+mal`, `me+corte ${CUERPO}`, `${GENTE} tiene ${CUERPO}/mancha/ronch/tos.`, 'mareo', 'no+me+siento+bien',
];
/** Una pregunta de salud: el sitio no la puede contestar, y se dice quién sí. */
function saludAnswer() {
  return html`<p><strong>No sé responder preguntas de salud.</strong> Si es grave, llame ahora a una ambulancia o vaya al centro de salud más cercano.</p>
    ${lista([['106', 'SAMU, ambulancias'], [LINEA_113, 'Ministerio de Salud, para consultas']])}`;
}

/** El mar que se retira puede ser un tsunami que llega. */
const SISMO = ['sismo', '~temblor', 'temblando', 'tembl', '~terremoto', '~tsunami', '~maremoto', 'replica', 'mar. retir/recog', 'retir/recog mar.', 'movio/mueve/moviend tierra/piso/suelo/todo', 'tiembl', 'remeci', 'mar. se salio/salido/saliendo/metio/metiendo', 'se+salio/metio mar.', 'se+movio fuerte', 'ola./olas. gigante', 'tierra/piso/suelo/todo movio/mueve/moviend'];
/** Un sismo o un tsunami: quién lo informa. El sitio solo los lee en cada actualización, y eso no sirve para decidir. */
function quakeAnswer(t, S) {
  return html`<p><strong>Si está en peligro, llame ahora</strong> al ${tel('115')} (Defensa Civil), al ${tel('116')} (Bomberos), al ${tel('106')} (ambulancias) o al ${tel('105')} (Policía).</p>
    ${dice(t, ['cuando', 'proximo', 'va a', 'habra']) ? html`<p>Nadie puede saber el día ni la hora del próximo sismo.</p>` : ''}
    <p>Si hay amenaza de tsunami para el Perú lo dice la <a href="https://www.dhn.mil.pe/portal/boletin-sismo-tsunami" rel="noopener" target="_blank">Dirección de Hidrografía y Navegación (DHN)</a>; los sismos los informa el <a href="https://ultimosismo.igp.gob.pe/" rel="noopener" target="_blank">IGP</a>. Consúltelos allí: este sitio los leyó por última vez el ${F.fmtDateTime(S.dash.generatedAt)}, y lo emitido después no está aquí.</p>
    <p>Los que leyó están en el <a href="#/noticias">mapa de alertas</a>.</p>`;
}

const angustiado = (t) => dice(t, ANGUSTIA) && !dice(t, EXAGERA);
const OTRAS = [[(t) => dice(t, SALUD), saludAnswer], [(t) => dice(t, SISMO), quakeAnswer], [angustiado, angustiaAnswer]];

/** Si la frase nombra un huaico, una inundación u otro peligro: en la respuesta de un lugar los teléfonos van primero. */
export const nombraPeligro = (t) => dice(t, TEMA) || dice(t, HECHO);

/** La respuesta de seguridad, o null si la frase no la pide. ``lugar``: el enlace al lugar que nombra, o ''. ``resto``: la frase
 * sin el nombre del lugar («Pampas de Hospital» no es una pregunta de salud). */
export function urgencia(t, S, lugar, resto = t) {
  if (piensaEnMorir(t)) return animoAnswer();
  if (dice(t, ['mar. retir/recog', 'retir/recog mar.'])) return quakeAnswer(t, S);
  if (esUrgente(t, lugar)) return emergencyAnswer(lugar);
  const otra = OTRAS.find(([es]) => es(resto));
  return otra ? otra[1](t, S) : null;
}

/** Nadie entendió la frase, no es una pregunta y habla de su gente o de un daño: los teléfonos van primero, y se dice que no
 * se entendió. Es lo que queda cuando alguien cuenta una emergencia con palabras que las listas no tienen. */
const DANO = ['cae', 'cay', 'llev', 'romp', 'raj', 'hund', 'golpe', 'grit', 'sangr', 'tapo', 'tapad', 'perdid', 'perdi.', 'viene', 'entrand', 'subiend', 'ayud', 'grave', 'urg', 'no+puedo', 'no+podemos', 'estamos', 'pas+algo'];
export function talvezUrgente(t) {
  if (preguntaDato(t) || dice(t, ESTUDIO) || t.length < 3 || (dice(t, DESPUES) && !lugarPropio(t))) return null;
  if (!dice(t, DANO) && !dice(t, [`mi/mis/nuestr ${GENTE} esta./estan./se./le./tiene/no.`])) return null;
  return html`${emergencyAnswer('')}<p>No entendí bien su mensaje. Si no es una emergencia, pruebe con otras palabras.</p>`;
}
