// Lo usa tests/test_control_por_distrito.py: el nivel que Mi zona da ahora a cada distrito, a cada hora.
import fs from 'node:fs';

const { placeSummary, levelHere } = await import(new URL('../../../public/assets/js/zona.js', import.meta.url));
const { alerts, times, places } = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));

/** El de «Rojo próximo aquí» es de otro día (``today`` es 0). */
const deAhora = (l) => (l && l.today !== 0 ? l.rank : 0);

process.stdout.write(JSON.stringify(times.map((iso) => {
  const now = Date.parse(iso);
  return Object.fromEntries(places.map((code) => [code, Math.max(0, ...placeSummary(alerts, code, now).lista.now.map((a) => deAhora(levelHere(a, code, now))))]));
})));
