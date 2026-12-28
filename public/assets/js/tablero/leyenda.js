// Qué quiere decir el nivel de un tema, junto a sus lugares. Un rojo del aviso de quebradas se leía como «ya se activaron».
import { html } from '../lib/dom.js';
import { PALABRA } from './cifras.js';
import { chip, enlace } from './piezas.js';

/** Las definiciones del SENAMHI, sin cambiar su sentido. Leídas el 28-12-2026; las mismas del boletín 074 de marzo de 2023. */
const DEFINE = 'https://www.senamhi.gob.pe/main.php?dp=amazonas&p=silvia';
export const SEVERIDAD = [
  [3, 'puede haber activación de severidad extrema, por lluvias intensas en áreas inestables'],
  [2, 'puede haber activación de severidad fuerte, por lluvias intensas en áreas inestables'],
  [1, 'puede haber activación de severidad moderada, por lluvias intensas'],
];

const QUEBRADAS = html`<section class="tb-leyenda"><h3>Qué significa cada nivel</h3>
  <p><strong>Es un aviso de lo que puede pasar, no un huaico confirmado.</strong> Que una quebrada se active quiere decir que baja un huaico: un flujo rápido de agua, lodo o piedras.</p>
  <ul>${SEVERIDAD.map(([rango, dice]) => html`<li>${chip(`r${rango}`, PALABRA[rango])} <strong>Nivel ${rango + 1}:</strong> ${dice}.</li>`)}<li><strong>Nivel 1:</strong> sin aviso.</li></ul>
  <p>Aquí un huaico ocurrido solo aparece si el equipo lo registró a mano. Los que ya ocurrieron los informan el ${enlace('https://www.gob.pe/indeci', 'INDECI y el COEN')}; sus víctimas y daños van en «Impacto humano».</p>
  <p class="tb-nota">Definiciones: ${enlace(DEFINE, 'SENAMHI')}.</p></section>`;

const LEYENDAS = { quebradas: QUEBRADAS };
export const leyenda = (id) => LEYENDAS[id] || '';
