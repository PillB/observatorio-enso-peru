// D1 de mentira sobre node:sqlite, con la misma interfaz que usan las Functions
// (prepare → bind → first / all / run, y batch en una transacción). `trips` cuenta los viajes a la base, que en
// Cloudflare son idas y vueltas por la red.
import { DatabaseSync } from 'node:sqlite';

class Statement {
  constructor(db, sql, args = []) {
    this.db = db;
    this.sql = sql;
    this.args = args;
  }

  bind(...args) {
    return new Statement(this.db, this.sql, args);
  }

  _stmt() {
    return this.db.sqlite.prepare(this.sql);
  }

  async first(col) {
    this.db.trips += 1;
    const row = this._stmt().get(...this.args);
    if (row === undefined) return null;
    const plain = { ...row };
    return col ? plain[col] : plain;
  }

  async all() {
    this.db.trips += 1;
    return this._rows();
  }

  _rows() {
    return { results: this._stmt().all(...this.args).map((r) => ({ ...r })), success: true, meta: { size_after: this.db.bytes() } };
  }

  async run() {
    this.db.trips += 1;
    return this._run();
  }

  _run() {
    const r = this._stmt().run(...this.args);
    return { success: true, meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid), size_after: this.db.bytes() } };
  }
}

export class FakeD1 {
  constructor() {
    this.sqlite = new DatabaseSync(':memory:');
    this.trips = 0;
  }

  /** Como D1: las páginas del archivo por su tamaño. */
  bytes() {
    return this.sqlite.prepare('SELECT page_count * page_size AS b FROM pragma_page_count(), pragma_page_size()').get().b;
  }

  prepare(sql) {
    return new Statement(this, sql);
  }

  async batch(stmts) {
    this.trips += 1;
    this.sqlite.exec('BEGIN');
    try {
      // Como D1: un SELECT dentro de un lote devuelve sus filas.
      const out = stmts.map((s) => (/^\s*SELECT/i.test(s.sql) ? s._rows() : s._run()));
      this.sqlite.exec('COMMIT');
      return out;
    } catch (e) {
      this.sqlite.exec('ROLLBACK');
      throw e;
    }
  }
}
