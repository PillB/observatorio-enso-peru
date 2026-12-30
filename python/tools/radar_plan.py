"""Qué imágenes de radar conviene pedir. Solo cuentas: aquí no se pide ni se guarda nada.

El día se parte en medias horas. De cada una se mira una imagen; si dibuja lluvia, se piden todas las de esa media hora y las de
la anterior, que es cuando la lluvia llegó. Así un día seco son 48 imágenes por radar en vez de 288, y de una tormenta quedan
todas. Más atrás de un día se mira una por hora. Lo que puede faltar: una tormenta que nace y termina entre dos miradas. Los radares ``VIVOS``,
cuando el pronóstico de 2 horas está prendido, se miran además cada 10 minutos: una mirada por media hora llegaría tarde para avisar."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Iterator, NamedTuple, Optional

from tools import radar_dibujo as dibujo

MEDIA = timedelta(minutes=30)
DE_CERCA = timedelta(hours=24)  # más atrás se mira una por hora
EN_LISTA = timedelta(hours=3)  # lo que el SENAMHI lista; lo anterior se pide por su nombre
CADA_VIVA = timedelta(minutes=9)  # entre dos miradas, cuando alguien espera el pronóstico: con imágenes cada 5 o 6 minutos sale cada 10 o 12
VIVOS = ("PIU", "LIM")
JUNTAS = timedelta(minutes=4)  # ningún radar publica dos imágenes con menos separación


class Radar(NamedTuple):
    nombre: str
    producto: str
    nivel: str
    medidas: tuple[int, int]
    ancho_mapa: int
    escala: dibujo.Escala
    cada: int  # minutos entre los nombres posibles: Lima publica cada 5 o 6 sin hora fija, y hay que probar todos
    moja: int  # puntos de lluvia que se mueven desde los que vale la pena verla entera: unos 10 km²


#: Piura e Ica publican la lluvia estimada en mm/h; Lima, solo la fuerza del eco. Medidas vistas el 24 de diciembre de 2026: si
#: cambian, la imagen se guarda igual y se avisa, porque quien la lea después tiene que volver a ubicar el mapa.
RADARES = {"PIU": Radar("Piura", "R05m_QC_QPE01", "E00p5", (1204, 1296), 1072, dibujo.MM_H, 5, 40),
           "ICA": Radar("Ica", "R05m_QC_QPE01", "E00p5", (1237, 1296), 1101, dibujo.MM_H, 5, 40),
           "LIM": Radar("Lima", "HRef", "E00p0", (1226, 1296), 1092, dibujo.DBZ, 1, 640)}


def media_hora(t: datetime) -> datetime:
    return t.replace(minute=t.minute // 30 * 30, second=0, microsecond=0)


def mas_nueva(faltan: dict[str, Optional[datetime]]) -> Optional[str]:
    """El radar al que le falta la imagen más nueva; ninguno si no falta nada."""
    return max((k for k, h in faltan.items() if h), key=lambda k: faltan[k], default=None)


class Visto:
    """Lo que se sabe de un radar: qué imágenes hay, cuáles no tenía el SENAMHI y en qué medias horas llovía."""

    def __init__(self, conocidas: dict[datetime, tuple[bool, Optional[int]]], moja: int):
        self.moja, self.hay, self.no = moja, set(), set()
        self.miradas: set[datetime] = set()
        self.mojadas: set[datetime] = set()
        for hora, (esta, mueve) in conocidas.items():
            self.anota(hora, mueve) if esta else self.no.add(hora)

    def anota(self, hora: datetime, mueve: Optional[int]) -> None:
        """``mueve`` en None: no se pudo leer. Vale como lluvia, para no perder justo la que importa."""
        self.hay.add(hora)
        self.miradas.add(media_hora(hora))
        if mueve is None or mueve >= self.moja:
            self.mojadas.add(media_hora(hora))

    def entera(self, t: datetime) -> bool:
        return t in self.mojadas or t + MEDIA in self.mojadas

    def mirar(self, t: datetime, ahora: datetime) -> bool:
        """Si falta mirar esa media hora: siempre en el último día; más atrás, las horas en punto y las que siguen a una con lluvia."""
        return t not in self.miradas and (ahora - t < DE_CERCA or t.minute == 0 or t - MEDIA in self.mojadas)

    def sabida(self, hora: datetime) -> bool:
        return hora in self.hay or hora in self.no


def _ultima(visto: Visto) -> datetime:
    return max(visto.hay, default=datetime.min.replace(tzinfo=timezone.utc))


def conviene_lista(visto: Visto, ahora: datetime, viva: bool = False) -> bool:
    """Si la lista puede traer algo que falta. Una imagen tarda unos 7 minutos en salir."""
    if viva and ahora - _ultima(visto) >= CADA_VIVA + timedelta(minutes=7):
        return True
    t = media_hora(ahora - timedelta(minutes=10))
    ultimas = [t - MEDIA * k for k in range(5)]
    return any(visto.entera(x) or x not in visto.miradas for x in ultimas)


def de_la_lista(visto: Visto, horas: list[datetime], ahora: datetime, con_lluvia: bool = True, viva: bool = False) -> Optional[datetime]:
    """De las que ofrece el SENAMHI, la que más falta: primero la media hora más nueva. Sin ``con_lluvia``, solo una por media hora. Si está ``viva``,
    antes que nada la última de todas."""
    faltan = [h for h in horas if not visto.sabida(h)]
    if viva and max(faltan, default=_ultima(visto)) - _ultima(visto) >= CADA_VIVA:
        return max(faltan)
    return _por_media_hora(visto, faltan, ahora, con_lluvia)


def _por_media_hora(visto: Visto, faltan: list[datetime], ahora: datetime, con_lluvia: bool) -> Optional[datetime]:
    for t in sorted(set(map(media_hora, faltan)), reverse=True):
        suyas = [h for h in faltan if media_hora(h) == t]
        if visto.mirar(t, ahora):
            return suyas[0]
        if con_lluvia and visto.entera(t):
            return suyas[-1]
    return None


def _nombres(t: datetime, hasta: int, cada: int) -> Iterator[datetime]:
    return (t + timedelta(minutes=m) for m in range(0, hasta, cada))


def por_nombre(visto: Visto, cada: int, ahora: datetime, dias: int) -> Optional[datetime]:
    """La que más falta de las que el SENAMHI ya no lista, de lo más nuevo a lo más viejo, sin pasar de los ``dias`` que guarda."""
    t = media_hora(ahora - EN_LISTA) - MEDIA
    while ahora - t <= timedelta(days=dias):
        prueba = _nombres(t, 30, cada) if visto.entera(t) else _nombres(t, 10, cada) if visto.mirar(t, ahora) else iter(())
        for hora in prueba:
            if not visto.sabida(hora) and not any(hora + timedelta(minutes=m) in visto.hay for m in range(1 - JUNTAS.seconds // 60, JUNTAS.seconds // 60)):
                return hora
        t -= MEDIA
    return None


def mas_vieja(hay: Callable[[int], bool], pista: int, tope: int = 400) -> int:
    """Cuántos días atrás llega lo que guarda el SENAMHI; 0, ni ayer. Empieza por lo que daba la última vez: si no cambió alcanza con
    preguntar por dos días. ``hay(n)``: si está lo de hace ``n`` días. Supone que lo más nuevo que eso también está."""
    tiene, falta, paso, prueba = 0, tope + 1, 1, min(max(pista, 1), tope)
    while falta - tiene > 1:
        if hay(prueba):
            tiene = prueba
        else:
            falta = prueba
        lejos = tiene + paso if falta > tope else falta - paso if tiene == 0 else 0
        prueba, paso = lejos if tiene < lejos < falta else (tiene + falta) // 2, paso * 2
    return tiene


#: Un radar apagado unos días se ve igual que imágenes borradas: detrás de donde parece terminar se mira también a estos días. Un hueco de 16 o más pasa por el final.
SALTOS = (2, 4, 8, 16)


def dias_de_mirar(serie: Iterable[tuple[str, int]]) -> str:
    """Lo aprendido de cuánto guarda, en palabras. Que hoy sean 8 días y ayer 7 no es un límite que crece: las más viejas son las mismas."""
    desde = [f"{datetime.fromisoformat(dia) - timedelta(days=n):%Y-%m-%d}" for dia, n in serie]
    if not desde:
        return "todavía no se midió cuánto guarda el SENAMHI"
    cambio = f"antes tenía desde el {min(desde)}" if min(desde) < desde[-1] else f"es lo más viejo que se vio en {len(desde)} días de mirar"
    return f"el SENAMHI tiene imágenes desde el {desde[-1]}" + (f"; {cambio}" if len(desde) > 1 else "")
