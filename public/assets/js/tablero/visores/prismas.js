// Cajas en 3D dibujadas de atrás hacia adelante. Las usan «El país en bloques» y «El punto de quiebre».
/** cajas: { x0, y0, x1, y1, z0, z1, color: [r,g,b], alfa, borde } en coordenadas del mundo; `punto(x,y,z)` → [px, py, fondo]. */
export function prismas(g, punto, cajas) {
  const c = (a, k) => `rgb(${a.map((v) => Math.min(255, Math.round(v * k))).join(',')})`;
  cajas.map((b) => ({ b, f: punto((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, 0)[2] })).sort((p, q) => p.f - q.f || p.b.z0 - q.b.z0).forEach(({ b }) => {
    const abajo = [[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]]; const A = abajo.map(([x, y]) => punto(x, y, b.z0)); const T = abajo.map(([x, y]) => punto(x, y, b.z1)); g.globalAlpha = b.alfa ?? 1;
    const cara = (p, color) => { g.fillStyle = color; g.beginPath(); p.forEach((q, i) => (i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1]))); g.closePath(); g.fill(); if (b.borde) { g.strokeStyle = b.borde; g.lineWidth = b.grueso ?? 0.6; g.stroke(); } else { g.strokeStyle = color; g.lineWidth = 0.5; g.stroke(); } };
    const luces = [0.8, 0.62, 0.72, 0.5]; for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; if ((A[j][0] - A[i][0]) * (T[i][1] - A[i][1]) - (A[j][1] - A[i][1]) * (T[i][0] - A[i][0]) > 0 && b.z1 - b.z0 > 0.01) cara([A[i], A[j], T[j], T[i]], c(b.color, luces[i])); }
    cara(T, c(b.color, 1));
    if (b.rayas) { g.strokeStyle = 'rgba(40,8,34,0.42)'; g.lineWidth = 1; for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; if ((A[j][0] - A[i][0]) * (T[i][1] - A[i][1]) - (A[j][1] - A[i][1]) * (T[i][0] - A[i][0]) <= 0) continue; for (let z = b.z0 + 2; z < b.z1; z += 2.6) { const p = punto(...abajo[i], z); const q = punto(...abajo[j], z); g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(q[0], q[1]); g.stroke(); } } }
  });
  g.globalAlpha = 1;
}
