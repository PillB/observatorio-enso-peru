// Lo usa tests/test_mi_zona_cuenta.py: cuántos avisos tiene cada departamento en Mi zona, a cada hora.
import fs from 'node:fs';

const { currentAlerts, touches } = await import(new URL('../../../public/assets/js/zona.js', import.meta.url));
const { alerts, times } = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const DEPS = Array.from({ length: 25 }, (_, i) => String(i + 1).padStart(2, '0'));

process.stdout.write(JSON.stringify(times.map((iso) => {
  const now = Date.parse(iso);
  return Object.fromEntries(DEPS.map((dep) => {
    const here = currentAlerts(alerts.filter((a) => touches(a, dep, now)), now);
    return [dep, here.now.length + here.soon.length];
  }));
})));
