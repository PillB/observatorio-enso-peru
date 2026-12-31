# «Alimentos» por periodos, con indicadores y fórmulas de cada persona

Lo que se suma a [Alimentos y cosechas](alimentos.md): los cuatro periodos de «Cómo amaneció», una franja de indicadores y fórmulas propias. El último mes sigue
siendo el de `precios.json`, cifra por cifra; lo comprueba una prueba.

## Los periodos

| Botón | Qué compara | De dónde sale |
|---|---|---|
| Desde el 1 nov | Los últimos 7 días frente al 1 al 7 de noviembre | `periodos.json` |
| Último mes (con el que abre) | El promedio de diciembre frente al de noviembre | `precios.json` |
| Último mes, con «cuatro semanas» en «Personalizar» | Los últimos 7 días frente a los mismos 7 de cuatro semanas antes | `periodos.json` |
| Última semana | 7 días frente a los 7 anteriores | `periodos.json` |
| Hoy | El último precio de cada ciudad frente al que dio antes | `periodos.json` |

Cambian las tarjetas, el mapa, la lista, la ficha, el departamento, los indicadores y las fórmulas. «Esta semana» no cambia, y lo dice. El periodo se guarda en el
navegador, aparte del de «Cómo amaneció».

* **«Hoy» no es siempre el día de hoy.** Las ciudades reportan lunes, miércoles y viernes. El día de referencia es el último con precio en la mitad de las que siguen
  reportando. En la lectura del 30 de diciembre era el lunes 28; en la del 31, el miércoles 30. Lima al por mayor llega casi a diario y lleva su propia fecha.
* **Se comparan las mismas variedades.** Si una deja de reportarse, el promedio se movería sin que cambie ningún precio.
* **En la semana y hoy la cifra del país es un promedio de ciudades;** en lo demás, la ciudad que queda en la mitad. En pocos días la mayoría no se mueve y la
  mediana daría 0. La cabecera de la columna lo dice.
* **Un dato que falta no es un cero:** dice «sin dato», y el departamento dice por qué.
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

Hay una tarjeta nueva, **la mayor alza al por mayor en Lima**. El 30 de diciembre el limón pasó ahí de S/ 2,38 a 5,92 y en las ciudades todavía no se veía.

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
| Alza anual de los alimentos y de todos los precios, sueldo mínimo | INEI y BCRP, en las series del BCRP | A mano, cada mes |
| Comer lo mínimo un mes, y qué parte es del sueldo mínimo y del ingreso formal | **Estimación del equipo:** línea de pobreza extrema de Lima 2025 del INEI (S/ 307 por persona) por cuatro y por el índice de alimentos | Con lo anterior |
| Siembras de agosto a octubre frente a las cinco últimas campañas | MIDAGRI, Reporte de siembras N° 08-2026 | A mano, cuando sale otro |
| Cultivos afectados y perdidos en Piura y Tumbes | MIDAGRI, Alerta Agropecuaria N° 5, preliminar | A mano |
| Inseguridad alimentaria, 2025 | INEI | A mano, cada año |
| Cultivo en riesgo alto o muy alto por el clima, en el país y por departamento | SENAMHI, geoservicio IDESEP | `python -m tools.alimentos_generales` |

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
| Series del BCRP | Se leen en su página; al programa le muestra una comprobación contra robots. Se copiaron a mano a `datos/bcrp_alimentos.json` |
| Alquiler y otros gastos del hogar | No son de alimentos |
| Hasta 40 000 ha afectadas, según gremios | Sin evaluación de campo; se nombra en la nota del dato oficial |

## Cómo se renueva

    cd python && python -m tools.alimentos_periodos      # SIEA, unos 20 segundos
    cd python && python -m tools.alimentos_generales     # SENAMHI, y lo escrito a mano

Los dos escriben en `public/assets/tablero/alimentos/`, y con `--mira` solo dicen qué saldría. **Nadie los corre solos todavía:** la renovación diaria está en espera. Mientras tanto las fechas se
ven y todo vence. Si uno de los dos archivos no llega, la página sigue con el último mes y lo dice.

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `python/enso/tablero/alimentos_periodos.py`, `alimentos_generales.py` | Las cuentas. Sin red |
| `publico/alimentos-periodos.js` | El mismo documento en otro periodo, y cómo se nombra cada uno |
| `publico/alimentos-indicadores.js` | Los indicadores hechos y las fórmulas. Sin HTML |
| `publico/alimentos-armador.js`, `alimentos-generales.js`, `alimentos-tabla.js` | El formulario, la franja y la lista con sus columnas |
| `mandos-suyos.js` | Indicadores y fórmulas en la ventana de cualquier subpestaña ([cómo se usa](subpestanas.md#con-periodo-indicadores-y-fórmulas)) |

    node --test python/tests/js/tablero-alimentos-periodos.test.mjs
    cd python && python -m pytest tests/test_tablero_alimentos_periodos.py
    cd python && python -m pytest -m browser --site-dir=../public tests/test_tablero_alimentos_mandos.py
