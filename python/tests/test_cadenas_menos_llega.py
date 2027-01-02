"""«Si llega menos, ¿cuánto sube el precio, por lo menos?» Mundos inventados donde se sabe la verdad, y cuentas hechas a mano. Nada de aquí mira un precio verdadero."""

import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import menos_llega as m  # noqa: E402
from enso.cadenas import menos_llega_corrige as corrige  # noqa: E402

CAL = m.calendario()
SEMANAS = len(CAL.mes)
#: Qué parte de la semana llega cada día, de lunes a domingo.
REPARTO = np.array([0.25, 0.12, 0.18, 0.12, 0.18, 0.10, 0.05])
#: Cuánto manda cada origen y cuánto se mueve, parecido a los cinco de verdad.
ORIGENES = [([0.3, 0.3, 0.2, 0.2], [0.2, 0.2, 0.5, 0.4]), ([0.7, 0.1, 0.1, 0.1], [0.25, 0.5, 0.5, 0.5]), ([0.7, 0.15, 0.15], [0.15, 0.4, 0.5]),
            ([0.5, 0.2, 0.2, 0.1], [0.2, 0.3, 0.5, 0.4]), ([0.5, 0.5], [0.3, 0.3])]


def _alimento(rng, parte, mueve, efecto, responde, comun, susto):
    """Día por día: el precio de hoy responde a lo que falta hoy, y lo olvida de a poco; los orígenes responden al precio de dos días antes."""
    parte, mueve = np.array(parte), np.array(mueve)
    va, golpe = np.zeros((SEMANAS + 1, len(parte))), rng.standard_normal((SEMANAS + 1, len(parte))) * mueve * 0.87
    for s in range(1, SEMANAS + 1):
        va[s] = 0.5 * va[s - 1] + golpe[s]
    llega, precio, origenes = np.empty((SEMANAS, 7)), np.full((SEMANAS, 7), np.nan), np.zeros((len(parte), SEMANAS))
    nivel, antes, demanda = 0.0, [0.0, 0.0], 0.06 * rng.standard_normal((SEMANAS, 7))
    for s in range(SEMANAS):
        espera = 1 + 0.5 * (va[s] @ parte)
        for d in range(7):
            manda = 1000 * REPARTO[d] * parte * np.maximum(0.02, 1 + va[s + 1] + comun[s] + responde * antes[-2])
            nivel = 0.9 * nivel - efecto * (manda.sum() / 1000 - REPARTO[d] * espera) + demanda[s, d] + (susto[s] if d == 0 else 0)
            llega[s, d], origenes[:, s] = manda.sum(), origenes[:, s] + manda
            antes = [antes[-1], nivel]
            precio[s, d] = np.exp(nivel) if d < 6 else np.nan
    media = np.nanmean(precio, 1)
    return m.Alimento(llega.sum(1), media, media, origenes, llega, precio)


def mundo(semilla=1, efecto=1.0, responde=0.0, comun=0.0, susto=0.0):
    """Cinco alimentos, con lo que llegó de los demás ya puesto. ``comun``: lo que les pasa a todos; ``susto``: cuánto sube el precio solo por eso."""
    rng = np.random.default_rng(semilla)
    todos = rng.standard_normal(SEMANAS)
    return m.con_los_demas([_alimento(rng, p, g, efecto, responde, comun * todos, -susto * todos) for p, g in ORIGENES], CAL)


def _verdad(efecto=1.0):
    """Con 10 % menos cada día de la semana, cuánto sube el precio medio de lunes a sábado en ese mundo. A mano: cada día suma su falta y olvida la décima parte."""
    nivel, suma = 0.0, 0.0
    for parte in REPARTO[:6]:
        nivel = 0.9 * nivel + efecto * parte
        suma += nivel
    return m.por10(suma / 6)


def _sube(limpios):
    return m.junta(limpios, CAL, veces=20).sube


# --- Las definiciones, a mano ----------------------------------------------------------------------------------------------

def test_lo_que_llega_se_compara_con_las_cuatro_semanas_de_antes():
    llega, sirve = np.array([80.0, 120, 90, 110, 90, 10, 1000]), np.ones(7, bool)
    x = m.causa(llega, sirve)
    assert np.isnan(x[:3]).all()                                        # con dos semanas antes no alcanza
    assert x[4] == pytest.approx(np.log(0.9))                           # 90 contra el promedio de 80, 120, 90 y 110
    assert (x[5], x[6]) == pytest.approx((-np.log(2), np.log(2)))       # 10 cuenta como la mitad, y 1000 como el doble


def test_una_semana_de_fiesta_no_entra_ni_es_vara_de_las_siguientes():
    llega, sirve = np.array([100.0, 100, 100, 20, 90]), np.array([1, 1, 1, 0, 1], bool)
    assert m.causa(llega, sirve)[4] == pytest.approx(np.log(0.9))


@pytest.mark.parametrize("lunes, entra", [(date(2024, 12, 23), False), (date(2024, 12, 30), False), (date(2025, 1, 6), True), (date(2023, 7, 24), False), (date(2024, 7, 22), False),
                                          (date(2024, 7, 29), True), (date(2024, 3, 25), False), (date(2025, 4, 14), False), (date(2020, 3, 9), False), (date(2020, 7, 6), True)])
def test_que_semanas_entran(lunes, entra):
    """El 28 de julio de 2024 fue domingo. El Viernes Santo cayó el 29 de marzo de 2024 y el 18 de abril de 2025."""
    assert CAL.sirve[(lunes - m.DESDE).days // 7] == entra


def test_de_la_pendiente_a_diez_por_ciento_menos():
    assert m.por10(1) == pytest.approx(11.11, abs=0.01)                 # un precio que sube lo mismo que baja la carga: 1 / 0,9
    assert m.por10(0) == 0


def test_las_faltas_se_cuentan_separadas():
    llega = np.full(SEMANAS, 100.0)
    desde = (date(2022, 5, 2) - m.DESDE).days // 7
    llega[[desde, desde + 2, desde + 10, desde + 20]] = [80, 80, 80, 92]   # la segunda es la misma racha y la última no llega a 10 %
    assert m.faltas(mundo()[0]._replace(llega=llega), CAL) == 2


# --- ¿Dice la verdad? ------------------------------------------------------------------------------------------------------

def test_con_un_efecto_los_tres_caminos_lo_encuentran():
    varios = mundo()
    ls, verdad = [m.simple(a, CAL) for a in varios], _verdad()
    assert 5 < verdad < 6
    for sale in (_sube(ls), m.junta_dias(varios, CAL).sube, _sube(m.por_semana_comun(ls, SEMANAS)), corrige.corregida(varios, CAL, 2).sube):
        assert verdad - 1.6 < sale < verdad + 1


def test_sin_efecto_ninguno_inventa():
    varios = mundo(efecto=0.0)
    ls = [m.simple(a, CAL) for a in varios]
    c = m.junta(ls, CAL, veces=200)
    assert abs(c.sube) < 0.8 and c.rango[0] < 0 < c.rango[1] and m.corridos(ls, CAL) > 0.05
    assert abs(m.junta_dias(varios, CAL).sube) < 1


def test_si_con_el_precio_alto_mandan_mas_la_simple_se_queda_corta_y_la_corregida_no():
    varios = mundo(responde=0.5)
    simple, corregida = _sube([m.simple(a, CAL) for a in varios]), corrige.corregida(varios, CAL, 2).sube
    assert simple < _verdad() - 1.5 and corregida > simple + 1 and corrige.responden(varios, CAL) > 0.1


def test_si_guardan_la_simple_se_pasa_y_la_corregida_lo_ve():
    """Con cuatro mundos: en uno solo, la corregida se mueve 2 o 3 puntos por azar."""
    mundos = [mundo(k, efecto=0.0, responde=-0.6) for k in range(4)]
    simple = np.mean([_sube([m.simple(a, CAL) for a in varios]) for varios in mundos])
    assert simple > 1 and abs(np.mean([corrige.corregida(varios, CAL, 2).sube for varios in mundos])) < simple / 2
    assert np.mean([corrige.responden(varios, CAL) for varios in mundos]) < -0.3


def test_cuanto_tendrian_que_guardar_para_que_todo_fuera_eso():
    """Si lo único que pasa es que con 10 % más de precio llega 3 % menos, la respuesta es 3."""
    y = np.random.default_rng(1).standard_normal((100, 1))
    assert m.guardar([m.Limpio(np.arange(100), y[:, 0], -0.3 * y)]) == pytest.approx(3)


def test_cuando_faltan_todos_se_descuenta_lo_de_los_demas():
    """Un golpe que les pasa a todos y además asusta: sin descontar lo de los otros, la cuenta se lo carga a cada uno."""
    varios = mundo(efecto=0.0, comun=0.1, susto=0.1)
    con = _sube([m.simple(a, CAL) for a in varios])
    sin = _sube([m.simple(a._replace(otros=np.random.default_rng(0).standard_normal(SEMANAS)), CAL) for a in varios])
    assert sin > 1.5 and abs(con) < sin / 2


# --- Lo que tiene que poder fallar -----------------------------------------------------------------------------------------

def test_el_precio_de_antes_no_sale_cero_por_algebra():
    """El precio se entera una semana antes de toda la falta. Si ese cambio se descontara, aquí saldría cero."""
    varios, rng = mundo(), np.random.default_rng(4)
    def adelanta(a):
        sabe = np.nan_to_num(m.causa(a.llega, CAL.sirve))
        return a._replace(precio=np.exp(np.cumsum(0.05 * rng.standard_normal(SEMANAS) - m.atras(np.r_[sabe, 0.0], -1)[:-1])))
    assert _sube([m.antes(a, CAL) for a in varios]) < 1
    assert _sube([m.antes(adelanta(a), CAL) for a in varios]) > 3


def test_los_otros_frescos_se_mueven_si_hay_un_susto_de_todos_y_no_si_no():
    quieto, asustado = mundo(), mundo()
    sube = [m.causa(a.llega, CAL.sirve) for a in asustado]
    empuja = np.cumsum(np.nan_to_num(-np.sum(sube, 0)))                 # lo que falta de uno les sube el precio a todos
    asustado = [a._replace(precio=a.precio * np.exp(empuja)) for a in asustado]
    assert abs(_sube([m.otros_frescos(quieto, n, CAL) for n in range(5)])) < 1
    assert _sube([m.otros_frescos(asustado, n, CAL) for n in range(5)]) > 5


def test_lo_de_los_demas_origenes_pesa_igual_que_lo_del_mayor():
    """Quitar el origen mayor sin más dejaba la falta mal medida: salía menos de la mitad con todo en orden. Y si se mueven juntos, los demás no cargan con lo del mayor."""
    varios = mundo()
    assert _sube([m.sin_el_mayor(a, CAL) for a in varios]) == pytest.approx(_sube([m.simple(a, CAL) for a in varios]), abs=1)
    juntos = [a._replace(otros=np.zeros(SEMANAS)) for a in mundo(comun=0.3)]
    assert _sube([m.sin_el_mayor(a, CAL) for a in juntos]) == pytest.approx(_sube([m.simple(a, CAL) for a in juntos]), abs=1)


def test_sin_cada_cosa_y_cada_una_con_su_nombre():
    alimentos = dict(zip(m.ALIMENTOS, mundo()))
    crisis = np.arange(SEMANAS) % 7 == 0
    sin = m.sin_cada(alimentos, CAL, crisis)
    campanias = [f"sin {c - 1}-{c}" for c in range(2019, 2027)]
    assert list(sin) == [*(f"sin {a}" for a in m.ALIMENTOS), m.NO_SE_GUARDAN, *campanias, m.SIN_CRISIS, "sin las semanas en que faltaron tres o más", "sin el origen mayor"]
    ls = [m.simple(a, CAL) for a in alimentos.values()]
    queda = CAL._replace(sirve=CAL.sirve & (CAL.campania != 2022))
    assert sin["sin 2021-2022"] == pytest.approx(m.junta([m.simple(a, queda) for a in alimentos.values()], queda, veces=20).sube)
    assert sin["sin papa"] == pytest.approx(_sube(ls[1:])) and sin[m.NO_SE_GUARDAN] == pytest.approx(_sube([ls[2], ls[3]]))


def test_sin_lo_de_todos_no_queda_nada_comun():
    suyos = m.por_semana_comun([m.simple(a, CAL) for a in mundo(comun=0.2)], SEMANAS)
    assert np.allclose(sum(l.y for l in suyos), 0) and np.allclose(sum(l.x for l in suyos), 0)


def test_la_falta_general_pide_tres_alimentos():
    llega = np.full((5, SEMANAS), 100.0)
    llega[:3, 200] = llega[:2, 210] = 80
    assert np.flatnonzero(m.generales([mundo()[0]._replace(llega=x) for x in llega], CAL)).tolist() == [200]


def test_un_acelerador_que_existe_se_ve():
    """El precio responde el doble en las semanas marcadas."""
    marca, rng = np.arange(SEMANAS) % 2 == 0, np.random.default_rng(3)
    limpios = []
    for a in mundo():
        x = np.nan_to_num(m.causa(a.llega, CAL.sirve))
        precio = np.exp(np.cumsum(-0.5 * x * (1 + marca) + 0.02 * rng.standard_normal(SEMANAS)))
        limpios.append(m.acelera(a._replace(precio=precio), CAL, marca))
    pesa = m._iguales(5, 2, 1)
    assert m.junta(limpios, CAL, pesa, 50).sube == pytest.approx(m.por10(0.5), abs=0.6) and m.corridos(limpios, CAL, pesa) < 0.01


# --- Lo que se decide ------------------------------------------------------------------------------------------------------

def _resultado(**cambia):
    """Uno que pasa todo. Los bordes de abajo son 4, 3,5 y 3, y la corregida, 6."""
    sin = {n: 4.0 for n in ("sin papa", m.NO_SE_GUARDAN, m.SIN_CRISIS)}
    r = {"cifra": m.Cifra(5.0, (4.0, 6.0), 0.003), "E1": {"papa": 8, "limon": 20}, "E2": m.Cifra(1.0, (0, 2)), "E3": m.Cifra(-1.0, (-2, 0)), "E5": sin,
         "E6": {"por día": m.Cifra(5.0, (3.5, 6)), "sin lo de todos": m.Cifra(4.0, (3.0, 6))}, "corregida": m.Cifra(6.0, (-3, 9))}
    return {**r, **cambia}


def test_el_piso_es_el_mas_bajo():
    assert m.piso(_resultado()) == 3.0
    assert m.piso(_resultado(corregida=m.Cifra(2.5, (-3, 9)))) == 2.5    # guardan: manda la corregida, por su centro y no por su borde
    assert m.palabra(_resultado()) == "efecto"


@pytest.mark.parametrize("cambia, falla, palabra", [
    ({"E1": {"papa": 7, "limon": 20}}, "E1", "no-se-ve"),
    ({"E2": m.Cifra(1.7, (0, 2))}, "E2", "asociacion"),
    ({"E2": m.Cifra(-1.7, (-3, 0))}, "E2", "asociacion"),
    ({"E3": m.Cifra(1.7, (0, 2))}, "E3", "asociacion"),
    ({"E3": m.Cifra(1.0, (-4, 5.5))}, "E3", "asociacion"),
    ({"cifra": m.Cifra(5.0, (4.0, 6.0), 0.005)}, "E4", "no-se-ve"),
    ({"E5": {"sin papa": 2.4, m.NO_SE_GUARDAN: 4.0, m.SIN_CRISIS: 4.0}}, "E5", "no-se-ve"),
    ({"E5": {"sin papa": 4.0, m.NO_SE_GUARDAN: 2.4, m.SIN_CRISIS: 4.0}}, "E5", "no-se-ve"),
    ({"E5": {"sin papa": 4.0, m.NO_SE_GUARDAN: 4.0, m.SIN_CRISIS: 3.2}}, "sin paros", "no-se-ve"),
    ({"corregida": m.Cifra(1.9, (0, 3))}, "piso", "no-se-ve"),
])
def test_cada_prueba_puede_fallar_sola(cambia, falla, palabra):
    r = _resultado(**cambia)
    assert m.fallas(r) == [falla] and m.palabra(r) == palabra


# --- Los archivos ----------------------------------------------------------------------------------------------------------

def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write("serie,lugar,fecha,valor,publicado\n" + "".join(f"{s},{donde},{d},{v},{d}\n" for s, donde, d, v in filas))


DIAS = [date(2025, 9, 1) + timedelta(days=n) for n in range(28)]           # una semana de más, con números que no se pueden usar


def _filas(clave, donde, vale, dias=DIAS):
    return [(clave, donde, d, vale if d < date(2025, 9, 22) else 9999) for d in dias]


def _ingreso():
    return [f for a in m.ALIMENTOS for f in _filas(f"ingreso.{a}", m.LIMA, 10)]


def _precios():
    series = {*m.ALIMENTOS, *m.DE_FABRICA, *(v for _, v in m.PAREJAS.values())}
    return [f for a in sorted(series) for f in _filas(f"precio-mayor.{a}", m.LIMA, 2, [d for d in DIAS if d.weekday() < 6])]


def _de_donde():
    """Dos departamentos, sus provincias, que repiten lo mismo, y el resto: el del país y el de un departamento, que ya está en el suyo."""
    partes = [("", "15", 6), ("", "12", 3), ("", "1501", 6), ("", "1201", 3), (".resto", "PE", 1), (".resto", "15", 0.5)]
    return [f for a in m.ALIMENTOS for resto, donde, v in partes for f in _filas(f"origen.{a}{resto}", donde, v)]


def test_lee_lo_que_hace_falta_y_nada_de_despues(tmp_path, monkeypatch):
    for nombre, filas in (("siea-ingreso", _ingreso()), ("siea-precio-lima", _precios()), ("siea-origen", _de_donde())):
        _escribe(tmp_path / f"{nombre}.csv.gz", filas)
    vio, tabla = [], m.Tabla
    monkeypatch.setattr(m, "Tabla", lambda filas, uso: vio.append(max(f[2] for f in filas)) or tabla(filas, uso))
    alimentos, fabrica = m.lee(tmp_path, date(2025, 9, 1), date(2025, 9, 15))
    assert set(vio) == {date(2025, 9, 21)} and len(vio) == 6
    papa = alimentos["papa"]
    assert papa.llega.tolist() == [70, 70, 70] and papa.precio.tolist() == [2, 2, 2] and len(fabrica) == 5
    assert sorted(papa.origenes.sum(1).tolist()) == [21, 63, 126]        # 1, 3 y 6 por día: nada contado dos veces


def test_las_semanas_de_paro_o_via_cortada_y_no_las_de_lluvia(tmp_path):
    (tmp_path / "semanas-crisis.csv").write_text("semana,lugar,causa,fuente,publicado\n2025-09-01,04,bloqueo,x,2025-10-01\n2025-09-08,04,lluvia,x,2025-10-01\n2025-09-15,12,via-cortada,x,2025-10-01\n")
    assert m.semanas_de_crisis(tmp_path, date(2025, 9, 1), date(2025, 9, 22)).tolist() == [True, False, True, False]
