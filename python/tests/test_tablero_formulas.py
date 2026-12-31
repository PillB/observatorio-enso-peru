"""Las fórmulas de los indicadores propios, comprobadas con otra cuenta: esta sale del documento del recolector y no de las filas que
arma la página, está en otro lenguaje y no comparte con formulas.js ni una línea. Lo que se compara es el valor, los lugares que
faltan y la fecha más vieja, con el día real guardado en las pruebas.
"""
from __future__ import annotations

import copy
import json
import math
import operator
import statistics
import subprocess
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import AHORA
from test_tablero_personal import dia_real  # noqa: F401 — es la misma respuesta de las fuentes

JS = Path(__file__).resolve().parents[2] / "public/assets/js/tablero"
CORRE = """
import { readFileSync } from 'node:fs';
const [{ afuera }, { MEDIDAS }, F, { POBLACION, PROVINCIA }] = await Promise.all(['modelo1', 'medidas', 'formulas', 'lugares-peru'].map((m) => import(`%s/${m}.js`)));
const { docs, ahora } = JSON.parse(readFileSync(0, 'utf8')), filas = afuera(docs, ahora), son = [];
const LIMITES = { nivel: [1, 2, 3], conteo: [1, 4, 5, 7, 150], porcentaje: [5, 30, 85], tasa: [100, 8000], precio: [2, 5] };
for (const m of MEDIDAS) {
  if (m.pais) son.push({ m, f: null, x: F.listo(m, filas) });
  for (const formula of F.formulasDe(m)) for (const donde of F.eligeDonde(formula, m) ? [[], ['20'], ['09', '20', '24']] : [[]]) for (const op of ['min', 'max']) for (const limite of [...LIMITES[m.tipo], -10, 20]) for (const semanas of F.FORMULAS[formula].semanas ? [1, 2, 4] : [2]) {
    const f = F.revisaFormula({ id: 'f1', formula, medida: m.id, donde, op, limite, semanas });
    if (f && !son.some((y) => JSON.stringify(y.f) === JSON.stringify(f))) son.push({ m, f, x: F.calcula(f, filas) });
  }
}
console.log(JSON.stringify({ POBLACION, provincias: Object.keys(PROVINCIA), son: son.map(({ m, f, x }) => ({ m, f, x: { ...x, usa: x.usa.length, usados: x.usa.map((i) => i.ambito.codigo) } })) }));
"""


@pytest.fixture(scope="session")
def dia_entero(dia_real) -> dict:  # noqa: F811
    """El día con los campos vacíos escritos, como los deja ``completo.js`` antes de que alguien lo lea: aquí las cuentas entran sin pasar por esa puerta."""
    vacios = dict.fromkeys(("denominador", "nivel", "motivo", "anterior", "enlace"))
    return {**dia_real, "externo": {**dia_real["externo"], "indicadores": [{**vacios, **i} for i in dia_real["externo"]["indicadores"]]}}


def _corre(docs: dict, ahora=AHORA) -> dict:
    entra = json.dumps({"docs": {**docs, "interno": None}, "ahora": int(ahora.timestamp() * 1000)})
    r = subprocess.run([_need_node(), "--input-type=module", "-e", CORRE % JS.as_uri()], input=entra, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


def _llega(valor: float, f: dict) -> bool:
    """¿Cumple el límite la cifra que se lee, con un decimal? En decimal exacto, y no con la cuenta de la página."""
    lee = Decimal(repr(round(valor, 9))).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return (operator.ge if f["op"] == "min" else operator.le)(lee, Decimal(str(f["limite"])))


def _suma_o_nada(valores) -> float | None:
    """Con uno que falta no hay suma: sería la de otro lugar o la de otra semana."""
    van = list(valores)
    return None if None in van or not van else sum(van)


def _parejos(ahora: list, antes: list) -> tuple[float | None, float | None]:
    """Los cortes en curso de cada día no se suman: el que dura tres días saldría tres veces. Se promedian los días con dato en los dos
    tramos, y vale con 7 de cada 10."""
    hay = [par for par in zip(ahora, antes, strict=True) if None not in par]
    return tuple(statistics.fmean(lado) for lado in zip(*hay)) if hay and len(hay) >= 0.7 * len(ahora) else (None, None)


class Aparte:
    """La cuenta aparte. Cada fórmula, como se la explicaría a alguien con una calculadora."""

    def __init__(self, docs: dict, dice: dict):
        self.todos, self.gente, self.provincias = docs["externo"]["indicadores"], dice["POBLACION"], dice["provincias"]

    def filas(self, familia: str, nivel: str) -> list[dict]:
        return [i for i in self.todos if i["id"].startswith(f"{familia}:") and i["ambito"]["nivel"] == nivel]

    def _dato(self, m: dict, i: dict):
        if m.get("saca") == "ocupadas":
            return 100 - 100 * i["valor"] / i["denominador"] if i["valor"] is not None and i["denominador"] else None
        return (i["nivel"] or {}).get("rango") if m["tipo"] == "nivel" else i["valor"]

    @staticmethod
    def _callado(i: dict) -> bool:
        return i["valor"] is None and (i["motivo"] or "").startswith("Menos de 5 personas")

    def chicos(self, m: dict, donde: list[str]) -> list[dict]:
        """Donde la fuente dice que son menos de 5 y no da el número: se sabe que va de 0 a 4."""
        return [i for i in self.filas(m["familia"], m["lugar"]["ambito"]) if self._callado(i) and (not donde or i["ambito"]["codigo"][:2] in donde)]

    def con_dato(self, m: dict, donde: list[str]) -> list[dict]:
        def de(estado: str) -> list[dict]:
            return [i for i in self.filas(m["familia"], m["lugar"]["ambito"]) if i["estado"] == estado and self._dato(m, i) is not None and (not donde or i["ambito"]["codigo"][:2] in donde)]

        son = de("vigente") or (de("atrasado") if m.get("boletin") else [])
        return self._con_cien_casos(son) if m.get("entre") else son

    def _con_cien_casos(self, son: list[dict]) -> list[dict]:
        grandes = {i["ambito"]["codigo"] for i in self.filas("dengue-se", "departamento") if (i["valor"] or 0) >= 100}
        return [i for i in son if i["ambito"]["codigo"] in grandes]

    def pais(self, m: dict) -> dict | None:
        i = next((i for i in self.todos if i["id"] == f"{m['familia']}:{m.get('sitio') or 'PE'}"), None)
        sirve = i and i["valor"] is not None and (i["estado"] == "vigente" or (i["estado"] == "atrasado" and m.get("boletin")))
        return i if sirve else None

    def habitantes(self, m: dict, codigo: str) -> float | None:
        if m["habitantes"] == "censo":
            return sum(self.gente.values()) if codigo == "PE" else self.gente[codigo]
        return next((i["denominador"] for i in self.todos if i["id"] == f"dengue-casos:{codigo}"), None)

    def cuenta(self, m: dict, f: dict):
        """El valor, o ``None`` si no se puede decir."""
        de, son = f["formula"], self._base(m, f)
        if de == "cambio":
            return None  # el día guardado no trae la lectura de ayer: se prueba aparte, en tablero-formulas.test.mjs
        if de in ("crece", "crecen", "creceMas", "anual", "temporada"):
            return self._en_semanas(de, m, f)
        if m.get("total") and not self._entera(m, f["donde"], son):
            return None
        return self._con_los_chicos(getattr(self, f"_{de}"), m, f, son) if son or m.get("total") else None

    def _en_semanas(self, de: str, m: dict, f: dict):
        """Por fechas y no por posición: cada tramo es de tal día a tal día."""
        por_lugar = de in ("crecen", "creceMas")
        semanas = [self._semanas(m, c) for c in f["donde"] or (sorted(self.gente) if por_lugar else ["PE"])]
        if por_lugar:
            return self._entre_lugares(de, f, [self._tramos(s, f["semanas"]) for s in filter(None, semanas)])
        if not all(semanas):
            return None
        return self._desde_noviembre(semanas) if de == "temporada" else self._cambio_entre([self._tramos(s, f["semanas"], de == "anual") for s in semanas])

    @staticmethod
    def _desde_noviembre(semanas: list[list[tuple]]):
        return _suma_o_nada(v for s in semanas for dia, v, _, _ in s if dia >= date(2026, 11, 1))

    @staticmethod
    def _cambio_entre(tramos: list[tuple]):
        hoy, antes = (_suma_o_nada(t) for t in zip(*tramos, strict=True))
        return 100 * (hoy / antes - 1) if hoy is not None and antes else None

    @staticmethod
    def _entre_lugares(de: str, f: dict, tramos: list[tuple]):
        alzas = [100 * (hoy - antes) / antes for hoy, antes in tramos if hoy is not None and antes is not None and antes >= 100]
        if not alzas or de == "creceMas":
            return max(alzas, default=None)
        return sum(_llega(a, f) for a in alzas)

    def _semanas(self, m: dict, codigo: str) -> list[tuple] | None:
        """(primer día, valor, el del año pasado, si está completa) de cada semana o de cada día de un lugar. Que la última semana sean
        menos de 5 personas no quita las de antes."""
        i = next((i for i in self.todos if i["id"] == f"{m['familia']}:{codigo}"), None)
        if not i or not (i["estado"] == "vigente" or self._callado(i)) or not (s := i.get("serie")):
            return None
        van, pasado = len(s["valores"]), s.get("haceUnAno") or [None] * len(s["valores"])
        return [(date.fromisoformat(s["desde"]) + timedelta(days=k * s["dias"]), v, pasado[k], k < van - s["incompletos"]) for k, v in enumerate(s["valores"])]

    @staticmethod
    def _tramos(son: list[tuple], semanas: int, anual: bool = False) -> tuple:
        """Lo de las últimas semanas completas y lo de las de antes, o las mismas del año pasado; ``None`` donde falta algo."""
        cada = son[1][0] - son[0][0]
        fin = max(dia for dia, _, _, completa in son if completa) + cada
        medio, inicio = fin - timedelta(weeks=semanas), fin - timedelta(weeks=2 * semanas)

        def valores(cual: int, desde: date, hasta: date) -> list:
            van = [s[cual] for s in son if desde <= s[0] < hasta]
            return van if len(van) * cada == (hasta - desde) else []

        ahora, antes = valores(1, medio, fin), valores(2, medio, fin) if anual else valores(1, inicio, medio)
        if not ahora or not antes:
            return None, None
        return _parejos(ahora, antes) if cada == timedelta(days=1) else (_suma_o_nada(ahora), _suma_o_nada(antes))

    def _base(self, m: dict, f: dict) -> list[dict]:
        if f["formula"] in ("proporcion", "tasa") and not f["donde"]:
            return [p] if (p := self.pais(m)) else []
        return self.con_dato(m, f["donde"]) if m["lugar"] else []

    def _con_los_chicos(self, hace, m: dict, f: dict, son: list[dict]):
        chicos = self.chicos(m, f["donde"]) if m["lugar"] and self.pais(m) not in son else []
        if f["formula"] == "total" or not chicos:
            return hace(m, f, son)
        # Con todos los callados en 0 y con todos en 4: si da lo mismo, el valor se sabe; si no, decir uno sería inventarlo.
        nada, todo = (hace(m, f, son + [{**i, "valor": v, "callado": True} for i in chicos]) for v in (0, 4))
        return nada if nada == todo else None

    def _entera(self, m: dict, donde: list[str], son: list[dict]) -> bool:
        """Una lista de solo los que tienen aviso vale si su total llegó y está casi entera."""
        hay = [i["valor"] for i in self.filas(m["total"], "departamento" if donde else "nacional") if i["estado"] == "vigente" and (not donde or i["ambito"]["codigo"] in donde)]
        return len(hay) == max(1, len(donde)) and len(son) >= 0.95 * sum(hay)

    def _contar(self, m, f, son):
        return sum(_llega(self._dato(m, i), f) for i in son)

    def _parte(self, m, f, son):
        return 100 * self._contar(m, f, son) / len(son)

    def _proporcion(self, m, f, son):
        con = [i for i in son if i["denominador"] is not None]
        abajo = sum(i["denominador"] for i in con)
        return 100 * sum(i["valor"] for i in con) / abajo if abajo else None

    def _con_gente(self, m, son) -> list[tuple[float, float]]:
        return [(i["valor"], g) for i in son if (g := self.habitantes(m, i["ambito"]["codigo"]))]

    def _tasa(self, m, f, son):
        con = self._con_gente(m, son)
        if len(con) < len(son) and any(i.get("callado") for i in son):
            return None  # de ese lugar no se sabe ni cuántos casos ni cuánta gente
        return 1e5 * sum(v for v, _ in con) / sum(g for _, g in con) if con else None

    def _tasaMaxima(self, m, f, son):  # noqa: N802 — se llama como la fórmula
        return max((1e5 * v / g for v, g in self._con_gente(m, son)), default=None)

    def _total(self, m, f, son):
        return sum(i["valor"] for i in son)

    def _maximo(self, m, f, son):
        return max(self._dato(m, i) for i in son)

    def _minimo(self, m, f, son):
        return min(self._dato(m, i) for i in son)

    def _mediana(self, m, f, son):
        return statistics.median(self._dato(m, i) for i in son)

    def _promedio(self, m, f, son):
        return statistics.fmean(i["valor"] for i in son)


@pytest.fixture(scope="module")
def dia_con_historia(dia_entero) -> dict:  # noqa: F811
    """El mismo día, con la historia por semana que publican el CDC y el MINSA: la del 28 de diciembre de 2026, con su última semana
    de dengue y de leptospirosis todavía incompleta."""
    # El día guardado no trae diarreas-se: se agrega con las filas del dengue, que son de los mismos lugares.
    series, docs = json.loads((Path(__file__).parent / "fixtures/tablero/series-semanales.json").read_text(encoding="utf-8")), copy.deepcopy(dia_entero)
    todos = docs["externo"]["indicadores"]
    assert not any(i["id"].startswith("diarreas-se:") for i in todos)
    todos += [{**copy.deepcopy(i), "id": i["id"].replace("dengue", "diarreas"), "denominador": None} for i in todos if i["id"].startswith("dengue-se:")]
    for i in todos:
        familia, codigo = i["id"].rsplit(":", 1)
        if serie := series.get(familia, {}).get(codigo):
            i["serie"] = serie
    return docs


@pytest.fixture(scope="module")
def dicho(dia_entero):  # noqa: F811
    return _corre(dia_entero)


def _distintas(docs: dict, dicho: dict) -> tuple[list, int]:
    """Las fórmulas que no dan lo mismo que la cuenta aparte, y cuántas dieron un valor."""
    aparte, mal, con_valor = Aparte(docs, dicho), [], 0
    for y in dicho["son"]:
        if y["f"] is None:
            continue
        espera, x = aparte.cuenta(y["m"], y["f"]), y["x"]
        con_valor += x["hay"]
        if (espera is None) == x["hay"] or (x["hay"] and not math.isclose(espera, x["valor"], rel_tol=1e-12, abs_tol=1e-12)):
            mal.append((y["f"], espera, x.get("valor"), x["extra"]))
    return mal, con_valor


def test_cada_formula_da_lo_mismo_que_una_cuenta_aparte(dia_entero, dicho):  # noqa: F811
    mal, con_valor = _distintas(dia_entero, dicho)
    assert mal == []
    assert con_valor > 250, f"solo {con_valor} fórmulas dieron un valor: el día guardado ya no prueba nada"


def test_lo_que_crece_da_lo_mismo_que_sumar_las_semanas_por_su_fecha(dia_con_historia):
    dicho = _corre(dia_con_historia)
    mal, _ = _distintas(dia_con_historia, dicho)
    assert mal == []
    con_valor = Counter(y["f"]["formula"] for y in dicho["son"] if y["f"] and y["x"]["hay"])
    pocas = {f: con_valor[f] for f in ("crece", "crecen", "creceMas", "anual", "temporada") if con_valor[f] < 3}
    assert not pocas, f"casi no se probaron: {pocas}"


def _calla_las_chicas(todos: list[dict], familia: str) -> None:
    suyos = [i for i in todos if i["id"].startswith(f"{familia}:") and i["ambito"]["nivel"] == "departamento" and i["valor"]]
    for i in sorted(suyos, key=lambda i: i["valor"])[:6]:
        i.update(valor=None, estado="sin_dato", motivo="Menos de 5 personas: no se da el número")


def _hay(dicho: dict) -> dict[str, bool]:
    return {json.dumps(y["f"]): y["x"]["hay"] for y in dicho["son"] if y["f"]}


def test_donde_la_fuente_calla_por_ser_menos_de_cinco_no_se_inventa_el_numero(dia_entero, dicho):  # noqa: F811
    """El CDC y el MINSA no dan un número de 1 a 4 personas. El mismo día, con las seis cifras más chicas de cada familia calladas: cada
    fórmula da un valor solo si sale igual con todas en 0 y con todas en 4."""
    docs = copy.deepcopy(dia_entero)
    for familia in ("dengue-se", "dengue-casos", "dengue-muertes", "diarreas-casos"):
        _calla_las_chicas(docs["externo"]["indicadores"], familia)
    despues = _corre(docs)
    mal, _ = _distintas(docs, despues)
    assert mal == []
    antes, ahora = _hay(dicho), _hay(despues)
    pierden = [y["x"]["extra"] for y in despues["son"] if y["f"] and antes[json.dumps(y["f"])] > ahora[json.dumps(y["f"])]]
    assert set(pierden) >= {"pida un límite de 5 o más", "hay lugares con menos de 5, sin número"}


def _del_pais(aparte: Aparte, m: dict):
    i = aparte.pais(m)
    return aparte._dato(m, i) if i else None


def test_el_total_del_pais_es_el_que_publica_la_fuente_y_nunca_una_suma(dia_entero, dicho):  # noqa: F811
    aparte = Aparte(dia_entero, dicho)
    listos = [y for y in dicho["son"] if y["f"] is None]
    assert [(y["m"]["id"], y["x"].get("valor")) for y in listos if _del_pais(aparte, y["m"]) != y["x"].get("valor")] == []


def test_el_dia_guardado_distingue_leer_el_total_de_sumar_los_departamentos(dia_entero, dicho):  # noqa: F811
    """Si dieran lo mismo, la prueba de arriba pasaría también con una suma."""
    aparte = Aparte(dia_entero, dicho)
    listos = [y for y in dicho["son"] if y["f"] is None and y["x"]["hay"] and y["m"]["lugar"] and y["m"]["tipo"] == "conteo"]
    assert [y["m"]["id"] for y in listos if y["x"]["valor"] != aparte._total(y["m"], None, aparte.con_dato(y["m"], []))]


def test_la_tasa_de_dengue_del_pais_es_la_incidencia_que_publica_el_cdc(dia_entero, dicho):  # noqa: F811
    publicada = next(i["valor"] for i in dia_entero["externo"]["indicadores"] if i["id"] == "dengue-incidencia:PE")
    [tasa] = [y["x"]["valor"] for y in dicho["son"] if y["f"] and y["f"]["medida"] == "dengue-casos" and y["f"]["formula"] == "tasa" and not y["f"]["donde"]]
    assert abs(tasa - publicada) < 0.01, "con la población del censo daría 6 % más que lo publicado"
