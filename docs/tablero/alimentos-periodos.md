# «Alimentos» por periodos, con indicadores y fórmulas de cada persona

Lo que se suma a [Alimentos y cosechas](alimentos.md): los cuatro periodos de «Cómo amaneció», una franja de indicadores y fórmulas propias. El último mes
es el de `precios.json`, cifra por cifra; lo comprueba una prueba. Cómo se arma: [alimentos-mes.md](alimentos-mes.md).

## Los periodos

| Botón | Qué compara | De dónde sale |
|---|---|---|
| Desde el 1 nov | Los últimos 7 días frente al 1 al 7 de noviembre | `periodos.json` |
| Último mes (con el que abre) | El promedio del mes frente al del anterior; [cuándo entra el mes nuevo](alimentos-mes.md#cuándo-entra-el-mes-nuevo) | `precios.json` |
| Último mes, con «cuatro semanas» en «Personalizar» | Los últimos 7 días frente a los mismos 7 de cuatro semanas antes | `periodos.json` |
| Última semana | 7 días frente a los 7 anteriores | `periodos.json` |
| Hoy | El último precio de cada ciudad frente al que dio antes | `periodos.json` |

Cambian las tarjetas, el mapa, la lista, la ficha, el departamento, los indicadores y las fórmulas. «Esta semana» no cambia, y lo dice. El periodo se guarda en el
navegador, aparte del de «Cómo amaneció».

* **«Hoy» no es siempre el día de hoy.** Las ciudades reportan lunes, miércoles y viernes. El día de referencia es el último con precio en la mitad de las que siguen
  reportando. En la lectura del 30 de diciembre era el lunes 28; en la del 31, el miércoles 30. Lima al por mayor llega casi a diario y lleva su propia fecha.
* **Se comparan las mismas variedades.** Si una deja de reportarse, el promedio se movería sin que cambie ningún precio.
* **En Lima al por mayor cada variedad cuenta según cuánto llega de ella.** Las toneladas son las de 2025, el último año completo antes de la emergencia
  (`data/tablero/alimentos-pesos-lima.json`). La papa blanca es ocho de cada diez toneladas: contando igual que las demás, el alza de la papa en cuatro semanas salía 50 % y es 77 %. Solo entran
  las variedades con precio en los dos tramos, y los pesos se reparten entre ellas. Una sin toneladas no cuenta; en aceite, fideos y frijol no se publican las de ninguna, y todas cuentan igual.
  La papa seca queda fuera. En las demás ciudades no se publica cuánto llega de cada variedad: ahí todas cuentan igual.
* **En la semana y hoy la cifra del país es un promedio de ciudades;** en lo demás, la ciudad que queda en la mitad. En pocos días la mayoría no se mueve y la
  mediana daría 0. La cabecera de la columna lo dice.
* **Un dato que falta no es un cero:** dice «sin dato», y el departamento dice por qué.
* **Cada mercado de Lima se atrasa por su cuenta.** Lo que llega de un alimento se cuenta hasta el último día en que reportaron todos los mercados por donde entra al menos la décima parte, y la nota dice cuál es. Con una semana de
  atraso queda sin dato.
* **Un precio imposible se salta y se cuenta.** En el historial del SIEA hay seis, como un azúcar a S/ 204.
* **«Hoy», frente al año pasado, es ese mismo día de la semana** (364 días antes), no el promedio de los días de al lado. Si ese día no se reportó, la columna dice «sin dato».
* **Lo que llega a Lima en un día** se compara con el mismo día de la semana anterior. Un solo día no basta para decir que un alimento está en riesgo.

### Desde cuándo se avisa un alza

| Periodo | Precio | Carne | Al por mayor, para confirmar |
|---|---|---|---|
| Desde el 1 nov y cuatro semanas | 30 % | 20 % | 20 % |
| Semana y hoy | 10 % | 10 % | 6,7 % |

Son criterio del equipo. Con 30 % en una semana no saldría casi ninguna. **Los cortes del costo de lo básico (5 % y 10 %) no cambian con el periodo:** son de un mes,
y con menos días es más difícil llegar. «Ningún departamento crítico en la semana» no quiere decir que esté bien: hay que mirar también el mes.

Hay una tarjeta nueva, **la mayor alza al por mayor en Lima**. El 30 de diciembre el limón pasó ahí de S/ 2,02 a 5,55 y en las ciudades todavía no se veía.

### Alternativas que se descartaron

| Ruta | Por qué no |
|---|---|
| Usar los periodos del resto del Tablero (`periodo.js`) para la cuenta | Suma hechos por semana. Un precio no se suma, y su calendario es otro. Se usan los mismos botones, nombres e identificadores |
| Pedir el SIEA desde el navegador | Son 175 000 filas, y la página dependería de un servicio que no es nuestro |
| Un solo corte de alza para todos los periodos | En «hoy» no saldría nunca nada, o en el mes saldría todo |
| Comparar «desde noviembre» con el año pasado, como en salud | El dato existe y se ve en la columna «Año». Desde noviembre interesa cuánto subió |

## Los indicadores

La franja trae seis y admite ocho. «Variaciones críticas» admite tres más, y la lista, siete columnas de once. Se eligen en «Personalizar». Elegir uno no quita ninguna alerta.

* **De la página:** departamentos críticos, costo de lo básico, alimentos que suben 10 % o más, los que llegan menos a Lima, cuánto cambió lo que llega y la mayor alza al
  por mayor. Siguen el periodo.
* **Generales** (`generales.json`): no siguen el periodo. Cada uno lleva su fecha y su enlace, y pasado su plazo dice «Atrasado».

| Dato | Fuente | Se renueva |
|---|---|---|
| Alza anual de los alimentos y de todos los precios, sueldo mínimo | INEI y BCRP, en las series del BCRP | Solo, cuando el BCRP publica |
| Comer lo mínimo un mes, y qué parte es del sueldo mínimo y del ingreso formal | **Estimación del equipo:** línea de pobreza extrema de Lima 2025 del INEI (S/ 307 por persona) por cuatro y por el índice de alimentos | Con lo anterior |
| Siembras de agosto a octubre frente a las cinco últimas campañas | MIDAGRI, Reporte de siembras N° 08-2026 | A mano; el robot avisa cuando sale otro |
| Cultivos afectados y perdidos en Piura y Tumbes | MIDAGRI, Alerta Agropecuaria N° 5, preliminar | A mano; el robot avisa cuando sale otra |
| Inseguridad alimentaria, 2025 | INEI | A mano, cada año |
| Cultivo en riesgo alto o muy alto por el clima, en el país y por departamento | SENAMHI, geoservicio IDESEP | Solo, cuando el SENAMHI publica |

**La estimación no es la canasta del INEI.** Dice cuánto cuesta comer lo mínimo, sin alquiler, transporte ni salud. Que pase de 100 % del sueldo mínimo quiere decir que con un solo
sueldo mínimo no se alimentan cuatro personas.

## Las fórmulas

Se arma una con un dato, un alimento o todos, una cuenta, un límite si hace falta y en qué departamentos. Sigue el periodo elegido.

| Dato | Cuentas | En Excel |
|---|---|---|
| Cambio en el periodo, cambio en un año, precio | El del medio, el más alto, el más bajo, promedio | `MEDIANA`, `MAX`, `MIN`, `PROMEDIO` |
| Los mismos | Cuántos llegan a un valor; qué porcentaje llega | `CONTAR.SI`; `CONTAR.SI ÷ CONTAR` |
| La canasta que cada uno arme, con sus kilos | Cuánto cuesta; cuánto cambió | `SUMAPRODUCTO` |

* Con «todos» se comparan los alimentos; con uno, los departamentos.
* El nombre se arma solo: uno escrito a mano podría decir otra cosa que la cuenta. No se guarda ningún texto libre.
* Un departamento sin precio de algo que lleva la canasta no entra: sin ese alimento saldría más barata.
* Caben doce por pantalla. «Volver a la vista original» no las borra.

## Lo que se revisó y no entró

| Fuente | Qué pasó |
|---|---|
| Combustible y otros temas | La página es solo de alimentos |
| Capa de frijol del SENAMHI | Pasa de 50 000 filas y el servidor la corta sin avisar |
| SIAT, SISAP, GeoRural y el monitor de heladas del MIDAGRI; SINPAD del INDECI; agroclima del SENAMHI | No responden desde fuera del Perú |
| `datosabiertos.gob.pe`, capas de GEOPERÚ | Rechazan al programa (418 y 403). No se rodeó |
| Alquiler y otros gastos del hogar | No son de alimentos |
| Hasta 40 000 ha afectadas, según gremios | Sin evaluación de campo; se nombra en la nota del dato oficial |

## Cómo se renueva

**Cada 15 minutos, en [Google Cloud](nube.md)** cuando está instalado. Si no, o si calla 45 minutos, en el trabajo `alimentos` de `tablero.yml`, cada 75 a 90:

1. A cada fuente se le hace una pregunta corta: ¿cambió algo?
2. Solo si cambió, o si la última lectura entera es de hace un día, se lee completa.
3. Lo leído y `estado.json` van a la base del Tablero, desde Google, o a la rama `data-alimentos`, desde GitHub. No se publica el sitio entero.
4. La página los pide a `/data/alimentos/` (`functions/_lib/alimentos-datos.js`) al abrir, cada 15 minutos y al volver a la pestaña. Conserva el periodo, los indicadores y las fórmulas que
   se hayan elegido.

| Fuente | Pregunta corta | Lectura entera | Cada cuánto publica |
|---|---|---|---|
| MIDAGRI, SIEA, para los periodos y para el último mes | La hora en que renovó su tablero, 109 kB, una vez para los dos | 176 000 filas, 20 s, una vez para los dos | Una vez al día. Cada ciudad, tres por semana |
| BCRP | Las cinco series, 5 kB | La misma | Una vez al mes |
| SENAMHI | Mes y número de filas de cada cultivo | Cinco capas | Una vez al mes |
| MIDAGRI, siembras y alerta | El número de la última edición | A mano: son PDF con cuadros dibujados | Cuando sale uno |

**Revisar cada 15 minutos no hace más nuevo un dato.** Hace que lo nuevo se vea a los pocos minutos de publicado. La página dice cuándo se revisó y, en la nota «i», hasta qué día llega cada
fuente.

**Lo que este trabajo no renueva:** la producción y el consumo por persona de `precios.json` ([qué sigue a mano](alimentos-mes.md#lo-que-sigue-a-mano)). El dato de
inseguridad alimentaria del INEI es anual: no hay otro hasta que publique el de 2026.

A mano, para mirar o para la copia que va con el sitio (con `--mira` los dos últimos no escriben):

    cd python && python -m tools.alimentos_refresca --carpeta /tmp/alimentos   # lo mismo que el robot
    cd python && python -m tools.alimentos_periodos                            # la copia del SIEA
    cd python && python -m tools.alimentos_generales                           # la copia de lo demás

### Con qué nombre pregunta

Todos los pedidos llevan `proyecto-datos-abiertos/1.0 (programa automatico)` (`enso/nombre.py`), sin nombre, correo ni cuenta de nadie. No se cambia para pasar un rechazo. El 31 de diciembre
de 2026 las cinco fuentes respondieron desde la nube con ese nombre: ninguna necesita una dirección del Perú. El BCRP rechazaba al nombre de fábrica de la biblioteca, y por eso antes se copiaba
a mano.

### Si algo falla

Una fuente que falla no frena a las otras ni borra lo último bueno. La página dice cuál, y la corrida, la causa y quién actúa. Con más de un día se abre la incidencia `enso-fp:alimentos`
(`alimentos-vigila.cjs`), que se cierra sola.

| Causa | Qué pasó | Quién actúa |
|---|---|---|
| `caida` | No responde, o responde vacío | Nadie: se vuelve a intentar en la lectura siguiente |
| `rechaza` | 401, 403, 429 y parecidos | El equipo: probar **una vez** desde el Perú con el mismo nombre. Si también rechaza, parar y pedir acceso |
| `comprobacion` | Una página contra robots, aunque venga con un 200 | El equipo: no se rodea. Pedir acceso u otra fuente oficial |
| `direccion` | 404 | El equipo: buscar la dirección nueva en la página de la institución |
| `forma` | Cambió una columna, un nombre o la base de un índice | El equipo: corregir el lector. Se vuelve a bajar entero cada 2 horas, no cada 15 minutos |
| `retenida` | Alguna fecha retrocede, falta un departamento o llegó menos de 80 % de lo que había | El equipo: mirar la fuente |
| `edicion` | Salió un PDF más nuevo | El equipo: escribir su cifra en `alimentos_generales.py` y su número en `EDICIONES` |

Si no responden ni la base ni la rama, la función sirve la copia del sitio, y una página abierta no cambia lo que muestra por algo más viejo. Si nadie revisó en una hora, dice «Atrasado».

### Rutas que se probaron y no se usan

| Ruta | Por qué no |
|---|---|
| Publicar el sitio entero cada 15 minutos | La publicación tarda más de una hora |
| Leer todo entero cada vez | 96 veces al día 176 000 filas para un dato que cambia una vez |
| Que la página pregunte a las fuentes | Cada visita sería un pedido, y el sitio solo permite pedir a su propio dominio |
| Rehacer la cuenta en Cloudflare | Dos cuentas de lo mismo, en dos lenguajes |
| Una corrida de GitHub que nunca termina | Ocupa una máquina todo el día |

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `python/enso/tablero/alimentos_periodos.py`, `alimentos_mes.py`, `alimentos_generales.py` | Las cuentas. Sin red |
| `alimentos_bcrp.py`, `alimentos_refresco.py`, `tools/alimentos_refresca.py` | El lector del BCRP, las reglas de la renovación (sin red) y quien hace los pedidos |
| `publico/alimentos-renueva.js` | Trae los archivos, los vuelve a pedir y dice cuándo se revisaron |
| `publico/alimentos-periodos.js` | El mismo documento en otro periodo, y cómo se nombra cada uno |
| `publico/alimentos-indicadores.js` | Los indicadores hechos y las fórmulas. Sin HTML |
| `publico/alimentos-armador.js`, `alimentos-generales.js`, `alimentos-tabla.js` | El formulario, la franja y la lista con sus columnas |
| `mandos-suyos.js` | Indicadores y fórmulas en la ventana de cualquier subpestaña ([cómo se usa](subpestanas.md#con-periodo-indicadores-y-fórmulas)) |

    node --test python/tests/js/tablero-alimentos-periodos.test.mjs
    cd python && python -m pytest tests/test_tablero_alimentos_periodos.py tests/test_tablero_alimentos_refresco.py
    cd python && python -m pytest -m browser --site-dir=../public tests/test_tablero_alimentos_mandos.py tests/test_tablero_alimentos_renueva.py
