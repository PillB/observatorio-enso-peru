"""La vuelta que corre en Google Cloud (``tools/tormentas_nube.py``) y la computadora que queda de respaldo.

El depósito de mentira sigue lo que dice la referencia de Cloud Storage: cada versión tiene su generación, y con ``ifGenerationMatch`` solo se
escribe encima de esa. En ``tablero-tormentas.yml`` el contenedor entero corre además contra otro depósito de mentira, que no es de este repositorio."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

for _biblioteca in ("numpy", "h5py", "cv2"):
    pytest.importorskip(_biblioteca)

from enso.tablero.ext_envio import NoGuardado  # noqa: E402
from enso.tablero.pro_red import FuenteError  # noqa: E402
from enso.tormentas import archivo  # noqa: E402
from tests.test_tormentas_apagada import Rapida, liviana  # noqa: E402,F401 — liviana es un fixture
from tests.test_tormentas_comprobacion import AHORA, pronostico  # noqa: E402
from tests.test_tormentas_equipo import Mac  # noqa: E402
from tools import equipo, tormentas_equipo as te, tormentas_nube as tn  # noqa: E402

UTC = timezone.utc


class Cubeta:
    """``falla(n, pedido)`` puede contestar en vez del depósito al pedido número ``n``, o levantar el error de red que quiera."""

    def __init__(self):
        self.guardados: dict[str, tuple[int, bytes]] = {}
        self.pedidos: list[str] = []
        self.falla = lambda _n, _p: None
        self.despues = lambda _p: None

    def deposito(self) -> tn.Deposito:
        return tn.Deposito(httpx.Client(transport=httpx.MockTransport(self._contesta)), "memoria", lambda _: None)

    def _contesta(self, p: httpx.Request) -> httpx.Response:
        self.pedidos.append(f"{p.method} {p.url.path}")
        r = self.falla(len(self.pedidos), p) or self._hace(p)
        self.despues(p)
        return r

    def _hace(self, p: httpx.Request) -> httpx.Response:
        if "computeMetadata" in p.url.path:
            return httpx.Response(200, json={"access_token": "pase"}) if p.headers.get("Metadata-Flavor") == "Google" else httpx.Response(403)
        if p.headers.get("Authorization") != "Bearer pase":
            return httpx.Response(401)
        if p.url.path.startswith("/upload/"):
            return self._recibe(p.url.params["name"], p.content, p.url.params.get("ifGenerationMatch"))
        if p.url.path.endswith("/o"):
            return self._lista(p.url.params["prefix"])
        nombre, _, copia = p.url.path.split("/o/", 1)[1].partition("/copyTo/b/memoria/o/")
        if nombre not in self.guardados:
            return httpx.Response(404)
        if copia:
            return self._recibe(copia, self.guardados[nombre][1], None)
        return self._entrega(p, nombre)

    def _lista(self, prefijo: str) -> httpx.Response:
        """Sin nada, Google no manda ni la lista vacía."""
        hay = [{"name": k, "updated": f"2026-12-28T00:{g:02}:00Z"} for k, (g, _) in self.guardados.items() if k.startswith(prefijo)]
        return httpx.Response(200, json={"items": hay} if hay else {})

    def _entrega(self, p: httpx.Request, nombre: str) -> httpx.Response:
        g, cuerpo = self.guardados[nombre]
        if p.url.params.get("alt") == "media":
            return httpx.Response(200, content=cuerpo, headers={"x-goog-generation": f"{g}", "x-goog-hash": f"crc32c=AAAAAA==,md5={_md5(cuerpo)}"})
        return httpx.Response(200, json={"name": nombre, "generation": f"{g}", "md5Hash": _md5(cuerpo)})

    def _recibe(self, nombre: str, cuerpo: bytes, espera) -> httpx.Response:
        g = self.guardados.get(nombre, (0, b""))[0]
        if espera is not None and int(espera) != g:
            return httpx.Response(412)
        self.guardados[nombre] = (g + 1, cuerpo)
        return httpx.Response(200, json={"name": nombre, "generation": f"{g + 1}", "md5Hash": _md5(cuerpo)})


def _md5(cuerpo: bytes) -> str:
    return base64.b64encode(hashlib.md5(cuerpo).digest()).decode()


class Nube:
    """Cada vuelta empieza en una carpeta nueva y vacía."""

    def __init__(self, lugar: Path):
        self.lugar, self.cubeta, self.vueltas, self.vio = lugar, Cubeta(), 0, []

    def calcula(self, raiz: Path) -> int:
        """Lo que hace una vuelta con su carpeta: mira lo que había y agrega lo suyo."""
        self.vio.append(sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file()))
        (raiz / "datos").mkdir(exist_ok=True)
        (raiz / "datos" / f"{self.vueltas}.npz").write_bytes(bytes([self.vueltas]) * 1000)
        (raiz / "turno").write_text("")
        equipo.guarda_estado(raiz, {"fallas": [], "enviado": "x"})
        return 0

    def corre(self, ahora: datetime = AHORA) -> list[str]:
        self.vueltas += 1
        raiz = self.lugar / f"{self.vueltas}"
        raiz.mkdir()
        return tn.una_vuelta(self.cubeta.deposito(), raiz, ahora, self.calcula)


@pytest.fixture
def nube(tmp_path) -> Nube:
    return Nube(tmp_path)


def test_cada_vuelta_encuentra_lo_que_dejaron_las_anteriores(nube):
    assert [nube.corre(), nube.corre(), nube.corre()] == [[], [], []]
    assert nube.vio == [[], ["datos/1.npz", "estado.json"], ["copiada", "datos/1.npz", "datos/2.npz", "estado.json"]]


def test_una_copia_al_dia_y_queda_la_de_antes_de_esa_vuelta(nube):
    """La copia sirve si lo nuevo sale mal: tiene que ser lo de antes, y no lo recién escrito."""
    lunes = datetime(2026, 12, 28, 0, 3, tzinfo=UTC)
    nube.corre(lunes - timedelta(minutes=15))
    antes = nube.cubeta.guardados[tn.MEMORIA][1]
    for minutos in (0, 15, 24 * 60 - 15):
        assert nube.corre(lunes + timedelta(minutes=minutos)) == []
    assert nube.cubeta.guardados["copia-lunes.tar"] == (1, antes)
    nube.corre(lunes + timedelta(days=1))
    assert {k for k in nube.cubeta.guardados} == {tn.MEMORIA, "copia-lunes.tar", "copia-martes.tar"}


def _error(_n, p):
    raise httpx.ConnectError("sin red", request=p)


def _solo_al_leer(codigo: int):
    return lambda _n, p: httpx.Response(codigo) if p.url.path.endswith(tn.MEMORIA) else None


@pytest.mark.parametrize("falla", [_error, lambda _n, _p: httpx.Response(403), lambda _n, _p: httpx.Response(200, text="<html>"), _solo_al_leer(403), _solo_al_leer(503)])
def test_sin_poder_leer_la_memoria_se_calcula_igual_y_no_se_guarda_encima(nube, falla):
    """Guardar encima borraría un año de cuenta por una falla de un minuto. Lo único que vale como la primera vez es un 404."""
    nube.corre()
    antes = dict(nube.cubeta.guardados)
    nube.cubeta.falla = falla
    (dicho,) = nube.corre()
    assert dicho.startswith("esta vuelta no recuerda las anteriores ni deja nada guardado") and nube.vio[-1] == []
    assert nube.cubeta.guardados == antes
    nube.cubeta.falla = lambda _n, _p: None
    assert nube.corre() == [] and "datos/1.npz" in nube.vio[-1]


def test_una_memoria_que_llega_cambiada_o_que_no_se_puede_abrir_no_se_usa(nube):
    nube.corre()
    g, cuerpo = nube.cubeta.guardados[tn.MEMORIA]
    nube.cubeta.falla = lambda _n, p: httpx.Response(200, content=cuerpo[:-1], headers={"x-goog-generation": f"{g}", "x-goog-hash": f"md5={_md5(cuerpo)}"}) \
        if p.method == "GET" and "/o/" in p.url.path else None
    assert "la memoria llegó distinta de como se guardó" in nube.corre()[0]
    nube.cubeta.falla = lambda _n, _p: None
    nube.cubeta.guardados[tn.MEMORIA] = (g, b"no es un tar")
    assert "ReadError" in nube.corre()[0] and nube.cubeta.guardados[tn.MEMORIA] == (g, b"no es un tar")


def test_un_nombre_que_sale_de_la_carpeta_no_se_escribe(nube, tmp_path):
    import io
    import tarfile
    with io.BytesIO() as b:
        with tarfile.open(fileobj=b, mode="w") as t:
            t.addfile(tarfile.TarInfo("../afuera"), io.BytesIO())
        nube.cubeta.guardados[tn.MEMORIA] = (1, b.getvalue())
    assert "OutsideDestinationError" in nube.corre()[0] and not (tmp_path / "afuera").exists()


@pytest.mark.parametrize("codigo", [429, 500, 503])
def test_un_tropiezo_de_google_se_intenta_otra_vez(nube, codigo):
    nube.cubeta.falla = lambda n, _p: httpx.Response(codigo) if n in (1, 3, 4, 6, 8) else None  # el pase, la lectura dos veces, la lista y la escritura
    assert nube.corre() == [] and tn.MEMORIA in nube.cubeta.guardados


def test_dos_vueltas_a_la_vez_no_se_borran_lo_suyo(nube):
    nube.corre()
    otra = nube.calcula

    def calcula(raiz):
        if nube.vueltas == 2:  # mientras esta calcula, corre otra entera
            nube.corre()
        return otra(raiz)
    nube.calcula = calcula
    assert nube.corre() == ["lo de esta vuelta no quedó guardado: SinDeposito: otra vuelta guardó antes que esta"]
    nube.calcula = otra
    nube.corre()
    assert "datos/3.npz" in nube.vio[-1] and "datos/2.npz" not in nube.vio[-1]


def test_si_se_pierde_la_respuesta_de_lo_que_si_se_guardo_no_es_una_falla(nube):
    perdidas = []

    def despues(p):
        if p.url.path.startswith("/upload/") and not perdidas:
            perdidas.append(1)
            raise httpx.ReadTimeout("no llegó la respuesta", request=p)
    nube.cubeta.despues = despues
    assert nube.corre() == [] and nube.cubeta.guardados[tn.MEMORIA][0] == 1


def test_lo_que_fallo_en_el_calculo_se_dice_y_lo_demas_se_guarda(nube):
    def calcula(raiz):
        equipo.guarda_estado(raiz, {"fallas": ["no se pudo enviar: HTTP 503"], "enviado": None})
        return 1
    nube.calcula = calcula
    assert nube.corre() == ["no se pudo enviar: HTTP 503"] and tn.MEMORIA in nube.cubeta.guardados


def test_si_falla_la_copia_del_dia_lo_nuevo_se_guarda_igual_y_la_copia_se_intenta_otra_vez(nube):
    nube.corre()
    nube.cubeta.falla = lambda _n, p: httpx.Response(403) if "/copyTo/" in p.url.path else None
    assert nube.corre() == nube.corre() == ["no quedó la copia del día: SinDeposito: no se pudo hacer la copia del día: HTTP 403"]
    nube.cubeta.falla = lambda _n, _p: None
    assert nube.corre() == [] and "datos/3.npz" in nube.vio[-1] and "copia-jueves.tar" in nube.cubeta.guardados


def test_si_alguien_borro_la_memoria_se_sigue_con_la_copia_mas_nueva(nube):
    """Empezar de cero, además, iría pisando las copias buenas, una por día."""
    for dia in range(4):
        nube.corre(AHORA + timedelta(days=dia))
    del nube.cubeta.guardados[tn.MEMORIA]
    nube.cubeta.guardados["copia-viernes.tar"] = (1, b"la mas vieja")
    nube.cubeta.guardados["copia-domingo.tar"] = (9, nube.cubeta.guardados["copia-domingo.tar"][1])
    assert nube.corre(AHORA + timedelta(days=4)) == ["tormentas.tar no estaba: se siguió con copia-domingo.tar"] and "datos/3.npz" in nube.vio[-1]
    assert nube.corre(AHORA + timedelta(days=4)) == [] and "datos/5.npz" in nube.vio[-1]


def test_un_deposito_que_no_existe_no_es_una_primera_vez(nube):
    nube.cubeta.falla = lambda _n, p: httpx.Response(404) if "/b/memoria/o" in p.url.path else None
    (dicho,) = nube.corre()
    assert "ni deja nada guardado: SinDeposito: no se pudo mirar qué hay guardado: HTTP 404" in dicho


def test_un_pase_vencido_en_el_camino_se_pide_otra_vez(nube):
    pases = iter(["viejo", "pase"])
    nube.cubeta.falla = lambda _n, p: httpx.Response(200, json={"access_token": next(pases)}) if "computeMetadata" in p.url.path else None
    assert nube.corre() == [] and tn.MEMORIA in nube.cubeta.guardados


@pytest.fixture
def apurada(monkeypatch):
    """Una vuelta a la que se le acaba el tiempo en dos décimas de segundo."""
    monkeypatch.setattr(tn, "BASTA_S", 0.2)
    monkeypatch.setattr(tn, "OTRA_S", 0.2)


def test_una_vuelta_que_se_traba_deja_guardado_lo_que_hizo(nube, apurada):
    """Sin esto, un paso que se trabara siempre haría pagar 9 minutos por vuelta y no dejaría contar un día más."""
    bien = nube.calcula

    def calcula(raiz):
        bien(raiz)
        try:
            time.sleep(20)  # un paso la suelta y sigue con otro, que se traba igual
        except tn.SeAcabo:
            time.sleep(20)
    nube.calcula = calcula
    empezo = time.monotonic()
    assert nube.corre() == ["la vuelta se cortó: SeAcabo: la vuelta llevaba 0.2 segundos: se dejó lo que faltaba"] and time.monotonic() - empezo < 5
    nube.calcula = bien
    assert nube.corre() == [] and "datos/1.npz" in nube.vio[-1]


def test_una_vuelta_que_se_paso_del_tiempo_no_pasa_por_buena(nube, apurada):
    """Contar los aciertos toma el corte como un aviso: sin decirlo aquí, el registro diría «bien» cada vez y nadie sabría que se está pagando."""
    bien = nube.calcula

    def calcula(raiz):
        bien(raiz)
        try:
            time.sleep(20)
        except tn.SeAcabo:
            return 0
    nube.calcula = calcula
    assert nube.corre() == ["la vuelta se cortó: SeAcabo: la vuelta llevaba 0.2 segundos: se dejó lo que faltaba"]


@pytest.mark.parametrize("donde, hace", [
    ("enso.tormentas.comprueba._huella", lambda raiz, comprueba, *_: comprueba.sanea(raiz)),
    ("enso.tormentas.archivo._interpreta", lambda raiz, _c, archivo, _g: archivo.abrir_dia(raiz, AHORA.date(), print)),
    ("enso.tormentas.goes._leer", lambda _r, _c, _a, goes: goes.leer(b"", "x"))])
def test_el_corte_no_se_toma_por_un_archivo_danado(tmp_path, monkeypatch, donde, hace):
    """Puede caer en cualquier instante: una línea buena se apartaría, y la cuenta es lo único que no se puede volver a hacer."""
    from enso.tormentas import comprueba, goes
    from tests.test_tormentas_comprobacion import linea_de
    (tmp_path / comprueba.NOMBRE).write_text(comprueba.sella(linea_de({})) + "\n")
    archivo.guardar(tmp_path, pronostico(AHORA))
    antes = (tmp_path / comprueba.NOMBRE).read_bytes()

    def cae(*_):
        raise tn.SeAcabo("ya")
    monkeypatch.setattr(donde, cae)
    with pytest.raises(tn.SeAcabo):
        hace(tmp_path, comprueba, archivo, goes)
    assert (tmp_path / comprueba.NOMBRE).read_bytes() == antes and not (tmp_path / comprueba.DANADAS).exists()


def test_una_descarga_que_sigue_en_camino_no_impide_guardar(nube, monkeypatch):
    """Lo que está a medias no va, y lo que desaparece entre mirar y guardar tampoco."""
    bien, agrega = nube.calcula, tn.tarfile.TarFile.add

    def calcula(raiz):
        bien(raiz)
        (raiz / "datos" / f"a.npz{tn.disco.APARTE}").write_bytes(b"media")
        (raiz / "datos" / "se-va.npz").write_bytes(b"x")

    def add(self, p, *a):
        if p.name == "se-va.npz":
            p.unlink()
        return agrega(self, p, *a)
    nube.calcula = calcula
    monkeypatch.setattr(tn.tarfile.TarFile, "add", add)
    assert nube.corre() == []
    nube.calcula = bien
    assert nube.corre() == [] and nube.vio[-1] == ["datos/1.npz", "estado.json"]


def test_el_limite_no_corta_lo_que_se_guarda(nube, apurada):
    subir = nube.cubeta._recibe

    def despacio(*a):
        time.sleep(0.5)
        return subir(*a)
    nube.cubeta._recibe = despacio
    assert nube.corre() == [] and tn.MEMORIA in nube.cubeta.guardados


def test_al_dia_que_se_estaba_contando_le_cuenta_como_un_intento(liviana, monkeypatch):  # noqa: F811
    """Y espera tres horas como cualquier otro que falla: la vuelta siguiente no se traba en lo mismo."""
    from enso.tormentas import comprueba
    dia = AHORA.date() - timedelta(days=1)
    archivo.guardar(liviana.raiz / "datos", pronostico(datetime.combine(dia, datetime.min.time(), UTC) + timedelta(hours=5)))

    def trabada(*_):
        raise tn.SeAcabo("la vuelta llevaba 480 segundos: se deja lo que falta")
    monkeypatch.setattr(comprueba, "comprobar_dia", trabada)
    e = liviana.da()
    assert e["enviado"] and e["intentos"][f"contar {dia}"]["van"] == 1
    assert liviana.da(15)["intentos"][f"contar {dia}"]["van"] == 1


def test_antes_de_que_google_la_corte_se_suelta_y_despues_se_mata_sola():
    """Entre soltarse y matarse alcanza para que cada uno de los pasos que siguen se trabe también, y después queda para guardar. Y no se suelta una
    vuelta lenta que anda: la que esperó a la NOAA y dedicó al pasado todo lo que puede."""
    from enso.tormentas import reconstruye, vuelta
    assert tn.BASTA_S + 5 * tn.OTRA_S < tn.TRABADA_S
    assert sum(vuelta.ESPERAS_S) + reconstruye.DURA.total_seconds() + 30 < tn.BASTA_S


def test_el_programa_no_espera_a_una_descarga_que_no_contesta():
    """Un hilo trabado tendría la máquina prendida, y pagando, hasta que Google la corte."""
    import os
    import subprocess
    import sys
    guion = """if True:
        import runpy, threading, time
        from tools import equipo, tormentas_equipo as te
        def una_vuelta(raiz, lee, trabada_s):
            threading.Thread(target=threading.Event().wait, args=(40,)).start()
            equipo.guarda_estado(raiz, {"fallas": [], "enviado": "x"})
        te.una_vuelta, time.sleep = una_vuelta, lambda _: None
        runpy.run_path("tools/tormentas_nube.py", run_name="__main__")"""
    r = subprocess.run([sys.executable, "-c", guion], cwd=Path(tn.__file__).parents[1], capture_output=True, text=True, timeout=20,
                       env={**os.environ, "ENSO_CUBETA": "x", "GCE_METADATA_HOST": "127.0.0.1:9", "NO_PROXY": "127.0.0.1"})
    assert r.returncode == 1 and "no recuerda las anteriores" in json.loads(r.stdout)["message"]


@pytest.mark.parametrize("fallas, sale", [([], 0), (["no se pudo enviar"], 1)])
def test_el_programa_termina_mal_si_algo_fallo_y_usa_lo_que_le_pasa_google(monkeypatch, capsys, fallas, sale):
    """``instala.sh`` y Google miran con qué terminó."""
    vio = {}

    def una_vuelta(raiz, lee, trabada_s):
        vio.update(clave=lee(), trabada_s=trabada_s)
        equipo.guarda_estado(raiz, {"fallas": fallas, "enviado": "2026-12-24T22:10:00Z"})
        return 1
    cubeta = Cubeta()
    cliente = httpx.Client(transport=httpx.MockTransport(cubeta._contesta))
    monkeypatch.setattr(httpx, "Client", lambda **_: cliente)
    monkeypatch.setattr(te, "una_vuelta", una_vuelta)
    monkeypatch.setenv("ENSO_CUBETA", "memoria")
    monkeypatch.setenv(te.SECRETO, "la clave\n")
    assert tn.main() == sale and vio == {"clave": "la clave", "trabada_s": tn.TRABADA_S}
    dicho = json.loads(capsys.readouterr().out)
    assert dicho["severity"] == ("ERROR" if sale else "INFO") and dicho["segundos"] == 0 and tn.MEMORIA in cubeta.guardados


def test_si_el_programa_no_llego_a_correr_no_pasa_por_bueno(nube):
    nube.calcula = lambda _raiz: 0
    assert nube.corre() == ["la vuelta no dejó dicho cómo le fue"]


@pytest.mark.parametrize("fallas, gravedad", [([], "INFO"), (["no se pudo enviar"], "ERROR")])
def test_el_registro_es_una_linea_que_google_entiende(fallas, gravedad):
    x = tn._dice(fallas, {"enviado": "2026-12-28T15:10:00Z", "avisos": ["á\nb"]}, 12.4)
    assert "\n" not in x and json.loads(x)["severity"] == gravedad and json.loads(x)["message"] and json.loads(x)["segundos"] == 12


# --- La computadora de respaldo -----------------------------------------------------------------------------------------------

def _titular(hora: str, cuenta=None, hecho: str = "2026-12-24T22:00:00Z") -> dict:
    return {"imagen": {"hora": hora}, "generadoEn": hecho, "comprobacion": cuenta}


@pytest.mark.parametrize("publicada, hizo, enviado", [("22:10", "callo", "10:00"), ("21:41", "callo", "10:00"), ("21:40", "envio", "22:10"), ("20:00", "envio", "22:10")])
def test_el_respaldo_envia_solo_si_lo_publicado_se_quedo_media_hora_atras(liviana, monkeypatch, publicada, hizo, enviado):  # noqa: F811
    """La última imagen es la de las 22:10."""
    from enso.tormentas import vuelta
    liviana.estado = {"respaldo": True, "enviado": "2026-12-24T10:00:00Z"}
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda *a, **k: corre(*a, **k, publicado=lambda: _titular(f"2026-12-24T{publicada}:00Z")))
    e = liviana.da()
    envia = hizo == "envio"
    assert e["fallas"] == [] and liviana.enviados == ["2026-12-24T22:10:00Z"] * envia
    assert [e[k] for k in ("titular", "enviado", "respaldo", "hizo")] == [f"2026-12-24T{publicada}:00Z", f"2026-12-24T{enviado}:00Z", True, hizo]
    assert not (liviana.raiz / "por-enviar.json").exists()  # no queda para después: sería más viejo que lo publicado
    assert len(archivo.recibidos(liviana.raiz / "datos", AHORA.date())) == envia


def test_mientras_la_otra_siga_callada_el_respaldo_envia_cada_vez(liviana, monkeypatch):  # noqa: F811
    """Lo que envió hace un cuarto de hora no quiere decir que la otra haya vuelto. Cuando vuelve, calla."""
    from enso.tormentas import vuelta
    cuenta, tablero = {"hasta": "2026-12-20"}, [_titular("2026-12-24T20:00:00Z", {"hasta": "2026-12-20"})]
    liviana.estado = {"respaldo": True}
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda raiz, red, _envia, *a: corre(raiz, red, lambda c: tablero.append(json.loads(c)), *a, publicado=lambda: tablero[-1]))
    liviana.da()
    for _ in range(3):
        liviana.da(15, imagen=True)
    assert len(tablero) == 1 + 4 and all(d["comprobacion"] == cuenta for d in tablero) and liviana.estado["titular"] == "2026-12-24T20:00:00Z"
    tablero.append({**tablero[-1], "generadoEn": "2026-12-24T23:59:00Z"})  # la otra, con la misma imagen
    e = liviana.da(15, imagen=True)
    assert len(tablero) == 1 + 4 + 1 and e["titular"] == tablero[-1]["imagen"]["hora"]


def test_la_vuelta_de_esta_computadora_mira_lo_publicado_antes_de_enviar(tmp_path, monkeypatch):
    """De punta a punta: con ``--respaldo si`` no se envía nada mientras la otra va al día."""
    from enso.tormentas import vuelta
    visto = []
    monkeypatch.setattr(te, "_publicado", lambda _cliente: visto.append("miró") or _titular("2026-12-24T22:10:00Z"))
    monkeypatch.setattr(vuelta.Vuelta, "corre", lambda self: {"fallas": [], "publicado": self._publicado()})
    assert te.una_vuelta(tmp_path, lambda: "x") == 0 and visto == ["miró"]


@pytest.mark.parametrize("publicado", [None, {}, {"imagen": None}, {"imagen": {"hora": "ayer"}, "comprobacion": None}, {"imagen": {"hora": "2026-12-24T22:10:00Z"}}])
def test_si_no_se_sabe_que_hay_publicado_el_respaldo_envia(liviana, monkeypatch, publicado):  # noqa: F811
    from enso.tormentas import vuelta
    liviana.estado = {"respaldo": True, "titular": "2026-12-24T22:10:00Z", "enviado": "2026-12-24T10:00:00Z", "cuenta": {"hasta": "2026-12-20"}}  # hace un rato sí había
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda *a, **k: corre(*a, **k, publicado=lambda: publicado))
    e = liviana.da()
    assert e["fallas"] == [] and e["hizo"] == "envio" and liviana.enviados == ["2026-12-24T22:10:00Z"]


def test_lo_que_envia_el_respaldo_lleva_la_cuenta_de_la_otra(liviana, monkeypatch):  # noqa: F811
    """La suya dice «llegaron 3 de 96»: casi todo lo publicado lo envió la otra."""
    from enso.tormentas import vuelta
    cuenta, cuerpos = {"desde": "2026-12-20", "hasta": "2026-12-23", "emitidos": 380, "esperados": 384}, []
    liviana.estado = {"respaldo": True}
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda raiz, red, _envia, *a: corre(raiz, red, cuerpos.append, *a, publicado=lambda: _titular("2026-12-24T20:00:00Z", cuenta)))
    liviana.da()
    assert json.loads(cuerpos[0])["comprobacion"] == cuenta


@pytest.mark.parametrize("enviado, publicada, hizo", [
    (None, "22:10", "ensayo"), ("2026-12-17T22:10:00Z", "22:10", "ensayo"), ("2026-12-17T22:20:00Z", "22:10", "callo"), (None, "22:20", "callo")])
def test_una_vez_por_semana_el_respaldo_envia_para_probar_que_puede(liviana, monkeypatch, enviado, publicada, hizo):  # noqa: F811
    """Así una clave vencida o un programa viejo se saben antes de que hagan falta. Con una imagen más vieja que la publicada, espera."""
    from enso.tormentas import vuelta
    cuenta, cuerpos = {"hasta": "2026-12-23"}, []
    liviana.estado = {"respaldo": True, **({"enviado": enviado} if enviado else {})}
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda raiz, red, _envia, *a: corre(raiz, red, cuerpos.append, *a, publicado=lambda: _titular(f"2026-12-24T{publicada}:00Z", cuenta)))
    assert liviana.da()["hizo"] == hizo and [json.loads(c)["comprobacion"] for c in cuerpos] == ([cuenta] if hizo == "ensayo" else [])


def test_despues_de_un_ensayo_calla_aunque_lo_publicado_sea_suyo(liviana, monkeypatch):  # noqa: F811
    """Quien lo instala lo enciende dos veces seguidas: la segunda no puede decir que Google se detuvo. Si de verdad se detuvo, a la media hora envía."""
    from enso.tormentas import vuelta
    tablero, corre = [_titular("2026-12-24T22:10:00Z")], vuelta.Vuelta
    liviana.estado = {"respaldo": True}
    monkeypatch.setattr(vuelta, "Vuelta", lambda raiz, red, _envia, *a: corre(raiz, red, lambda c: tablero.append(json.loads(c)), *a, publicado=lambda: tablero[-1]))
    assert [liviana.da()["hizo"], *(liviana.da(10, imagen=True)["hizo"] for _ in range(4))] == ["ensayo", "callo", "callo", "envio", "envio"]


def test_si_no_se_puede_leer_lo_publicado_vale_lo_de_la_vuelta_anterior(liviana, monkeypatch):  # noqa: F811
    """Con Google detenido, una lectura que falla no puede cambiar la cuenta de los aciertos publicada por la de esta computadora, que es casi nada."""
    from enso.tormentas import vuelta
    cuenta, falla, corre = {"hasta": "2026-12-20"}, [], vuelta.Vuelta
    tablero = [_titular("2026-12-24T22:00:00Z", cuenta)]

    def publicado():
        if falla:
            raise FuenteError("no se pudo leer lo publicado: HTTP 503")
        return tablero[-1]
    monkeypatch.setattr(vuelta, "Vuelta", lambda raiz, red, _envia, *a: corre(raiz, red, lambda c: tablero.append(json.loads(c)), *a, publicado=publicado))
    liviana.estado, falla[:] = {"respaldo": True, "enviado": "2026-12-24T10:00:00Z"}, [1]
    assert liviana.da()["fallas"] == ["no se pudo enviar: no se pudo leer lo publicado: HTTP 503"] and len(tablero) == 1, "sin nada de antes, no envía"
    falla.clear()
    hizo = [liviana.da(1)["hizo"]]
    falla[:] = [1]
    for _ in range(4):
        e = liviana.da(10, imagen=True)
        hizo.append(e["hizo"])
        assert e["fallas"] == [] and "no se pudo leer lo publicado: HTTP 503" in e["avisos"]
    assert hizo == ["callo", "callo", "envio", "envio", "envio"] and [d["comprobacion"] for d in tablero] == [cuenta] * 4


def test_sin_imagen_nueva_no_dice_que_envio_ni_que_callo(liviana):  # noqa: F811
    assert liviana.da()["hizo"] == "envio" and "hizo" not in liviana.da(1)


class Tablero:
    """Recibe como el de verdad (``guardarDocumento``): solo uno más nuevo que el que tiene. Y muestra como él (``publica``): lo leído en el último
    minuto, aunque en la base ya haya otro."""

    def __init__(self, doc: dict):
        self.docs, self.copia = [doc], (None, None)

    def muestra(self, ahora) -> dict:
        if self.copia[0] is None or ahora - self.copia[0] >= timedelta(seconds=60):
            self.copia = (ahora, self.docs[-1])
        return self.copia[1]

    def recibe(self, cuerpo: bytes) -> str:
        doc = json.loads(cuerpo)
        if doc["generadoEn"] <= self.docs[-1]["generadoEn"]:
            raise NoGuardado("HTTP 409: Ya hay un documento igual de nuevo o más nuevo.", self.docs[-1]["generadoEn"])
        self.docs.append(doc)
        return "guardado"


@pytest.fixture
def dos(liviana, tmp_path, monkeypatch):  # noqa: F811
    """La Mac y el respaldo al lado de n8n, con la nube detenida hace dos horas. Los dos despiertan a la vez."""
    from enso.tormentas import vuelta
    tablero = Tablero(_titular("2026-12-24T20:00:00Z", {"hasta": "2026-12-23", "emitidos": 380}))
    uno, otro = liviana, Mac(tmp_path / "otro")
    otro.noaa = Rapida()
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda *a, **k: corre(*a, **k, publicado=lambda: tablero.muestra(max(uno.hora, otro.hora))))
    for m in (uno, otro):
        m.estado, m.envia = {"respaldo": True, "enviado": "2026-12-24T10:00:00Z"}, tablero.recibe
    return uno, otro, tablero


@pytest.mark.parametrize("segundos, envian, hizo, enviado", [(-2, 2, "envio", "22:10"), (0, 1, "callo", "10:00"), (2, 1, "callo", "10:00")])
def test_dos_respaldos_a_la_vez_no_se_estorban_ni_pierden_la_cuenta(dos, segundos, envian, hizo, enviado):
    """El otro da su vuelta entera entre que uno mira lo publicado y envía lo suyo. Si el del otro salió más nuevo, el tablero no recibe el de
    uno, y nada falló: hay un pronóstico al día. Desde ahí envía uno solo."""
    uno, otro, tablero = dos
    cuenta = tablero.docs[0]["comprobacion"]
    otro.hora += timedelta(seconds=segundos)

    def despues_del_otro(cuerpo: bytes) -> str:
        assert otro.da()["fallas"] == []
        return tablero.recibe(cuerpo)
    uno.envia = despues_del_otro
    e = uno.da()
    uno.envia = tablero.recibe
    assert len(tablero.docs) == 1 + envian
    assert [e[k] for k in ("fallas", "hizo", "enviado")] == [[], hizo, f"2026-12-24T{enviado}:00Z"], "lo que el tablero no recibió no cuenta como enviado"
    assert [m.da(15, imagen=True)["fallas"] for _ in range(4) for m in (uno, otro)] == [[]] * 8
    assert [d["comprobacion"] for d in tablero.docs] == [cuenta] * (1 + envian + 4), "uno por imagen, y siempre con la cuenta de la nube"


@pytest.mark.parametrize("respaldo, motivo, guardado, falla", [
    (True, "HTTP 409: ya hay uno", "2026-12-24T23:59:00Z", False), (False, "HTTP 409: ya hay uno", "2026-12-24T23:59:00Z", True),
    (True, "HTTP 401: No autorizado.", "", True), (True, "HTTP 409: ya hay uno", "2026-12-24T20:00:00Z", True)])
def test_que_le_ganen_es_una_falla_salvo_para_un_respaldo(dos, respaldo, motivo, guardado, falla):
    """Una clave que no sirve se dice aunque lo publicado sea más nuevo. Y a Google, que envía siempre, nadie tendría que ganarle."""
    uno, _, tablero = dos

    def rechaza(_cuerpo):
        raise NoGuardado(motivo, guardado)
    uno.envia, uno.estado["respaldo"] = rechaza, respaldo
    e = uno.da()
    assert (e["fallas"], e.get("hizo")) == (([f"no se pudo enviar: {motivo}"], None) if falla else ([], "callo"))
    assert len(tablero.docs) == 1 and (uno.raiz / "por-enviar.json").exists() is falla


def test_uno_que_quedo_de_antes_se_descarta_si_ya_hay_otro_mas_nuevo(dos):
    """Pasa cuando se pierde lo guardado y se sigue con la copia: trae un pronóstico sin enviar, y el tablero ya tiene los de después."""
    uno, _, tablero = dos
    uno.estado["respaldo"], uno.caido, uno.envia = False, True, Mac.envia.__get__(uno)
    assert uno.da()["fallas"] and (uno.raiz / "por-enviar.json").exists()
    tablero.docs.append(_titular("2026-12-24T22:10:00Z", hecho=f"{uno.hora + timedelta(minutes=1):%Y-%m-%dT%H:%M:%SZ}"))
    uno.envia = tablero.recibe
    e = uno.da(2)
    assert (e["fallas"], e["hizo"], len(tablero.docs)) == ([], "callo", 2) and not (uno.raiz / "por-enviar.json").exists()


def test_quien_no_es_respaldo_no_pregunta(liviana, monkeypatch):  # noqa: F811
    from enso.tormentas import vuelta
    corre = vuelta.Vuelta
    monkeypatch.setattr(vuelta, "Vuelta", lambda *a, **k: corre(*a, **k, publicado=lambda: pytest.fail("no hacía falta")))
    assert liviana.da()["fallas"] == [] and len(liviana.enviados) == 1


def test_estado_del_respaldo_dice_que_la_otra_va_al_dia_o_que_se_detuvo(tmp_path):
    def dice(**e):
        equipo.guarda_estado(tmp_path, {"imagen": "2026-12-24T22:10:00Z", "respaldo": True, "fallas": [], **e})
        lineas, bien = te.informe(tmp_path, AHORA)
        return lineas[1], bien
    assert dice(titular="2026-12-24T22:00:00Z") == ("bien   última imagen que envió la otra computadora, y esta es el respaldo: 17:00 del 24/12", True)
    assert dice(titular="2026-12-24T20:00:00Z", enviado="2026-12-24T22:10:00Z") == ("bien   última imagen enviada al tablero: 17:10 del 24/12", True)
    assert dice(titular="2026-12-24T20:00:00Z")[1] is False


@pytest.mark.parametrize("opcion, queda", [("si", True), ("no", False)])
def test_se_elige_con_una_orden_y_se_recuerda(tmp_path, monkeypatch, opcion, queda, capsys):
    monkeypatch.setenv("ENSO_TORMENTAS", str(tmp_path))
    assert te.main(["--respaldo", opcion]) == 0 and equipo.lee_estado(tmp_path)["respaldo"] is queda and capsys.readouterr().out


@pytest.mark.parametrize("contesta, sale", [
    (httpx.Response(200, json=_titular("x")), _titular("x")), (httpx.Response(200, text="null"), None), (httpx.Response(200, text="<html>"), "JSONDecodeError"),
    (httpx.Response(200, json=[]), "HTTP 200"), (httpx.Response(503, json={"error": "La base no responde."}), "HTTP 503"), (None, "ConnectError")])
def test_lo_publicado_se_lee_del_tablero_sin_clave(contesta, sale):
    """Que no haya nada y que no se pueda leer son cosas distintas: lo segundo se prueba tres veces y se dice."""
    veces, esperas = [], []

    def mira(p):
        veces.append(p)
        assert p.url.path == "/api/tablero/tormentas" and "Authorization" not in p.headers
        if contesta is None:
            raise httpx.ConnectError("sin red", request=p)
        return contesta
    cliente = httpx.Client(transport=httpx.MockTransport(mira))
    if isinstance(sale, str):
        with pytest.raises(FuenteError, match=f"no se pudo leer lo publicado: {sale}$"):
            te._publicado(cliente, esperas.append)
        assert len(veces) == 3 and esperas == [2, 8]
    else:
        assert te._publicado(cliente, esperas.append) == sale and len(veces) == 1
