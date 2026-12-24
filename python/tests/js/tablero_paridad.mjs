// Lee de la entrada {documentos: [...], registros: [...]} y escribe los veredictos del validador en JavaScript. Lo usa
// python/tests/test_tablero_consola.py para compararlos con el esquema y las reglas del contrato (validar.py).
import { readFileSync } from 'node:fs';

import { validarDocumento } from '../../../functions/_lib/tablero-documento.js';
import { fallasDeRegistro } from '../../../public/admin/tablero-campos.js';

const { documentos, registros } = JSON.parse(readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify({
  documentos: documentos.map((d) => [...new Set(validarDocumento(d).map((f) => f.regla))]),
  registros: registros.map((r) => fallasDeRegistro(r).length === 0),
}));
