// Ayudas cortas para los visores que se dibujan en SVG: siguen el tema claro u oscuro de quien mira.
export const tx = (x, y, t, { c = '', s = 13, p = 500, a = 'start', o = 1 } = {}) => `<text class="d-t ${c}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${s}" font-weight="${p}" text-anchor="${a}"${o < 1 ? ` opacity="${o.toFixed(2)}"` : ''}>${t}</text>`;
export const ca = (x, y, w, h, c, { r = 0, o = 1, x: e = '' } = {}) => `<rect class="${c}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(0, w).toFixed(1)}" height="${Math.max(0, h).toFixed(1)}"${r ? ` rx="${r}"` : ''}${o < 1 ? ` opacity="${o.toFixed(2)}"` : ''} ${e}/>`;
export const li = (d, c, w = 1.5, { o = 1, r = '' } = {}) => `<path class="l ${c}" d="${d}" stroke-width="${w}"${o < 1 ? ` opacity="${o.toFixed(2)}"` : ''}${r ? ` stroke-dasharray="${r}"` : ''}/>`;
export const pu = (x, y, r, c, { o = 1, e = '' } = {}) => `<circle class="${c}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}"${o < 1 ? ` opacity="${o.toFixed(2)}"` : ''} ${e}/>`;
export const poli = (p) => p.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join('');
export const parte = (t, n) => { const f = ['']; for (const w of t.split(' ')) { if ((f.at(-1) + w).length > n && f.at(-1)) f.push(''); f[f.length - 1] += `${w} `; } return f.map((x) => x.trim()); };
